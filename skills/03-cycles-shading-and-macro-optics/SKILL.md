---
name: 03-cycles-shading-and-macro-optics
description: Configure Blender 4.5 Principled BSDF v2 materials (Burley SSS, SEM secondary-electron shaders, brushed 18k gold) and millimeter-accurate macro DOF optics at 6-8s/frame. Use when a material or a lens reads wrong in look-dev.
metadata:
  status: prose-only
---

# Skill 03 — Cycles Shading, HDRI Lighting & Macro DOF Optics

## Core Speed & Realism Rules (`sdk/monarch_blender_v16/cycles_materials.py` & `scene_and_optics.py`)
1. **Zero-Ray-Explosion Surface Shaders (`~6–8s/frame` on 2 Xeon vCPUs):**
   - **STRICTLY BANNED:** `ShaderNodeAmbientOcclusion` inside Cycles surface node trees! Inside SSS/multi-bounce materials it multiplies rays across bounces and explodes render time from `7s/frame` to `49s/frame`.
   - Use **`ShaderNodeNewGeometry -> Pointiness`** for zero-cost ridge/groove melanin variation and **`ShaderNodeLayerWeight -> Facing`** for grazing rim behavior.
2. **Calibrated Subsurface Scattering (`BURLEY`, Never `RANDOM_WALK`):**
   - On `2` CPU cores at `3–4 spp`, always set `bsdf.subsurface_method = "BURLEY"`.
   - Keep `Subsurface Scale` physically proportional to specimen thickness (`0.012 – 0.018` for a `4 mm` arthropod; `0.18` turns chitin pale/fleshy!).
3. **True Scanning Electron Micrograph (`SEM`) Shader:**
   - Use `build_sem_micrograph_material()` (`Layer Weight` dark core `(0.028, 0.018, 0.008)` -> warm sputter-gold rim `(1.00, 0.91, 0.68)` + `Emission Strength ~ 0.35` + high-frequency micro-pit `Bump`).
   - Place cutaway muscles/tendons/resilin slightly in front (`-Y`) of opaque coxal shells so internal anatomy is clearly illuminated by the frontal-upper SEM detector light.
4. **Macro Depth-of-Field (`aperture_fstop`) Scale Calibration:**
   - Blender's camera DOF assumes `1 Blender unit = 1 meter`.
   - **Meter-scale scenes (`1 unit = 1 m`):** Use standard photographic stops (`f/2.8 – f/5.6`).
   - **Millimeter-scale macro scenes (`1 unit = 1 mm`):**
     - `f/3.4` acts like `f/3400` -> infinite DOF (background clutter stays distractingly sharp!).
     - `f/0.08` blurs the hero organism's own eyes/legs and introduces bokeh noise at `4 spp`.
     - **Sweet Spot (`75mm` lens at `8–13 mm` focus distance):** Lock `aperture_fstop` to **`0.48 – 0.65`**! Keeps the entire `4 mm` specimen tack-sharp while melting distant foliage into creamy emerald-gold optical bokeh.
