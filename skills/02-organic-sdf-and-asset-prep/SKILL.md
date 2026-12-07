---
name: 02-organic-sdf-and-asset-prep
description: Build watertight organic Smooth-SDF sculptures, concentric-capped precision gears, micro-setae bristles, and sanitized grounded glTF assets. Use when a creature, gear or set has to be built from scratch rather than reused.
metadata:
  status: prose-only
---

# Skill 02 — Smooth-SDF Organic Sculpting & glTF Asset Sanitization

## When to Use
Whenever a shot features biological organisms, anatomical cutaways, precision mechanical gears, or imported CC0 `.glb` showcase props.

## Core Rules & Reusable SDK (`sdk/monarch_blender_v16/`)
1. **Organic Creatures & Anatomy (`sculpt_sdf.py`):**
   - **BANNED:** Intersecting raw spheres/capsules/cones with visible hard seams.
   - Compose body segments (head, pronotum, mesonotum, tergites, ocular collars) using `smin(a, b, k=0.10..0.18)` on a fine voxel grid (`~0.02 mm` pitch -> `80k–120k` triangles) and extract via `extract_watertight_sdf_mesh()`.
   - Seat convex compound eyes inside a **smooth raised sclerotized collar (`smin`)** — NEVER boolean-subtract (`smax(sdf, -d_sock)`) sharp eye sockets at coarse voxel pitch, which creates jagged terraced lips.
   - Add `250–350` outward surface-normal sensory micro-setae (`distribute_surface_setae()`) so rim sunlight catches realistic biological fuzz.
2. **Curved Biological & Horological Gears:**
   - **BANNED:** Single-vertex triangle-fan caps on curved gear condyles (causes ugly radial shading streaks).
   - Cap curved gear strips with **6–8 concentric domed vertex rings + Taubin smoothing** (`projects/planthopper-gears-v16-pilot/build_organic_assets_v16.py`).
   - Always call `trimesh.repair.fix_winding(part)` and `if part.volume < 0: part.invert()` on **every individual sub-mesh BEFORE `trimesh.util.concatenate(parts)`** (inverted `-Y` normals cause dark/blue metal shading and OIDN speckles!).
3. **Downloading & Sanitizing `.glb` Assets (`scene_and_optics.py`):**
   - Download CC0 `.glb` files from `KhronosGroup/glTF-Sample-Assets` or `mrdoob/three.js` via `https://api.github.com/repos/{owner}/{repo}/contents/{path}` with `Accept: application/vnd.github.raw`.
   - Call `strip_basisu_from_glb()` if a model uses `KHR_texture_basisu`.
   - Call `import_and_ground_gltf()` to automatically strip ALL `"shadowquad"`, `"icosphere"`, and `"firefly"` helper meshes across nested hierarchies before grounding tires/feet to exact `Z = 0.000`.
