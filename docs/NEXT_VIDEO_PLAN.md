# Why the level is not there — and the plan for the next video

Written because the answer "pipeline same hai" is false. The pipeline is **not** the
same as the planthopper pilot. Below is the diff, in the repo, with numbers.

---

## 1. The measurement, not an opinion

| what made the pilot look expensive | v17 ultra pilot (18.4 s) | bombardier film (620 s) |
|---|---|---|
| creature | **8 separate SDF/PLY meshes** — body, eyes, antennae, wax tuft, setae, 4 leg pairs (`assemble_nymph_rig`) | spheres, cones, cylinders built with `bpy.ops.mesh.primitive_*` |
| chitin shader | `build_chitin_sss_material` — sub-surface, layered, joint-darkened | flat `principled()` with a procedural stripe |
| environment | **downloaded GLB plant** (`DiffuseTransmissionPlant.glb`, scaled 42×, parented, fireflies stripped) + a 64×64 leaf grid mounted on a **recoil pivot** | one 34–120 m plane with a dark material |
| light | **HDRI IBL** (`spruit_sunrise_1k.hdr`, rotated, 1.08 strength) plus rig | 3 SUN lamps, no HDRI, no environment light |
| secondary motion | leaf recoil spring, droplet ballistics, pollen motes, spin trails | motes only, added today |
| camera | `SecondOrderDynamics` + `aim_camera_with_shake` + whip zooms + speed ramps | `motion_kit` orbit + in-shot cuts (added today) |
| post | **compositor**: FOG_GLOW halation + lens distortion/dispersion (`setup_blender45_optical_compositor`), grain, vignette | none — Cycles output goes straight to PNG |
| shot length | 8 shots, **2.3 s average** | 61 shots, **10 s each** |
| cost | 552 frames @ 540×960 spp4 = **9.08 s/frame**, 83.6 min | 14,880 frames @ 720×405 spp4 = 2.3–3.3 s/frame, 9.5–13.6 h |

**Every single row is a difference in production design, not in the renderer.** Both
run Cycles on the same two cores.

## 2. The five things we are doing wrong

1. **We used a template kit to make 61 shots.** An archetype engine (`card`, `lab`,
   `section`, `foam`, `duel`) produces consistency; a film needs *contrast*. Six
   templates repeated across twenty minutes reads as a slideshow no matter how the
   light is set. The pilot had no templates: every scene was built for its beat.
2. **No asset layer in the bombardier project.** No HDRI, no textures, no organic
   meshes, no props, no environment models. The tools were already in the repo
   (`sculpt_sdf.extract_watertight_sdf_mesh`, `sculpt_sdf.distribute_surface_setae`,
   `cycles_materials.build_chitin_sss_material`, `assets/hdr/*.hdr`) and the fast-lane
   rewrite never called them.
3. **No post at all.** Halation, lens dispersion, grain and vignette are 30–40 % of
   what makes a render read as photographed. The pilot had them inside Blender's
   compositor; the bombardier engines composite nothing.
4. **Ten-second shots with one subject.** Even with cuts inside the shot, a beat that
   lasts ten seconds needs ten seconds of invented behaviour. The pilot never asked
   that of a shot.
5. **The container is bigger than the machine.** At pilot density (6–9 s/frame at
   these pixel counts) a 620 s film is **25–40 hours** of pure render on 2 vCPU, per
   look cycle. That is the arithmetic that forced every shortcut above: fewer assets,
   faster shaders, fewer setups. The long runtime did not make the film cheaper, it
   made it flatter.

## 3. Plan for the next video — "Wet Leaf", 90 seconds

Same science, same script assets, **cut to the 24 beats that can each be dressed
fully**. 16:9, 24 fps, master 1920×1080 (tier B: render 720×405, Lanczos + unsharp).

**Target density:** 6–9 s/frame per plate, i.e. the pilot's density.
**Budget:** 2,160 frames × 7 s ≈ **4.2 h render**, plus ~3 h of look iteration.
That fits. 620 s does not.

### Shot list (24 shots, 3.75 s average, no shot over 5 s)

| # | beat | build |
|---|---|---|
| 1 | wet leaf at night, rain hits, beetle silhouette | GLB/procedural leaf set + HDRI + droplet sim-lite |
| 2 | beetle abdomen raised, aiming | organic rig, SSS chitin, rim + HDRI |
| 3 | toad jaw opens, tongue dark | SDF toad head, silhouette only |
| 4 | swallow: camera inside the throat | tube set, wet specular, particles |
| 5 | inside the gut, first muffled pop | x-ray plate + flash + shake |
| 6 | toad recoils, vomits | toad mass + wet particles + shockwave |
| 7 | beetle walks out, mucus strings | organic rig, mucus shader, droplets |
| 8 | cutaway: two tanks filling | x-ray language (kept — it works) |
| 9 | valve cracks, 5 nL inlet | macro on the valve, fill-line animation |
| 10 | chamber: enzyme wall | SSS wall + sacs |
| 11 | ignition: 100 °C in milliseconds | emissive core + heat shimmer + speed ramp |
| 12 | pressure slams the valve | mechanical motion + shake |
| 13 | jet: 10 m/s, 667 Hz pulse train | plume + strobe flicker + slow-mo ramp |
| 14 | synchrotron: living beetle in the beam | x-ray plate + beam sweep |
| 15 | thirteen pops | bar/strobe graphic at pilot quality |
| 16 | the claim card | kinetic typography (compositor layer) |
| 17 | kitchen test: two beakers, turns brown | lab set, real glassware, live colour ramp |
| 18 | Metrius foams instead of firing | foam body + bubbling |
| 19 | the ladder: four rungs | exploded build with real parts |
| 20 | one precursor, two chemicals | gene map card |
| 21 | Kobe: 37 beetles to 37 toads | tray set, macro |
| 22 | counter to 562 days | typography + clock |
| 23 | injector blueprint | line-art plate (kept) |
| 24 | end card | typography |

### What gets built before any shot is rendered

1. **`asset_kit.py`** — one beetle rig from SDF (`sculpt_sdf`) with elytra, head,
   pronotum, six legs, antennae, setae distribution; chitin SSS material; a wet
   variant. Same for the toad head and the Metrius body.
2. **`set_kit.py`** — three dressed sets: wet leaf litter (leaf cards with the
   vendored textures, water normals, HDRI world), lab bench (hardwood, glassware),
   gut interior (tube + wet shader). Each set gets its own HDRI rotation and light
   rig — no global "one light language".
3. **`post_kit.py`** — `setup_blender45_optical_compositor` (glare + lens dispersion)
   plus grain, vignette, per-shot grade. Applied at render, not at compose.
4. **Effects**: emissive motes, droplets, steam wisps, spark burst, shockwave ring.

### Checkpoints (I stop and show you, not after the whole thing)

- **C0 — assets**: beetle rig + leaf set, 3 stills. ~1 h.
- **C1 — one hero shot, fully dressed, 4 s, 96 frames.** If this does not read as
  the pilot's level, nothing after it will, and we change the approach here. ~1 h.
- **C2 — 20 s sequence, 6 shots.** ~2 h.
- **C3 — full 90 s master.** ~5 h.

### What happens to the 620 s film

It stays as the long explainer, but it is **not** the level-first piece and I will
stop presenting it as if it were. Once "Wet Leaf" proves the density, the long film
can be rebuilt act by act with the same assets — or cut down from the 90 s.

---

## 4. The honest one-liner

We did not fail at lighting or at rendering. We took an 18-second, hand-built,
asset-heavy, composited pilot and tried to reproduce its look with a template engine
and no assets across 620 seconds on two CPU cores. That is why the environment is
missing, the animations are missing, and the "things" are missing: **there were never
any things to begin with.** The next video builds the things first.


---

## C2 rendered — 2026-12-04

| item | value |
|---|---|
| shots | S01 leaf idle, S02 abdomen raise, S03–S04 gut |
| frames | 372 @ 24 fps = 15.5 s |
| resolution | 720×405 render → 1080p finish |
| sampling | Cycles 3 spp + OpenImageDenoise, adaptive off |
| cost | **9.6 s/frame** (was 17.4 s before this pass) |
| motion | mean frame-to-frame Δ **2.68 %**, p90 5.05 % (pilot 0.53 %) |
| finish | unsharp 52 %, cos² vignette 0.34, mono grain 3.2 — in `compose_wetleaf.py`, not Cycles |

Speed pass that got 17.4 → 9.6 s: rain cylinders → keyframed falling drops,
`render.use_persistent_data = True`, spp 4 → 3, hair 3000 → 900 with children off,
SSS 0.0. Full 90 s at this rate ≈ 5.7 h of machine time.

Artwork still weak and known: leaf blades read as smooth green plastic (no veins,
no serration), beetle is olive-tan rather than black-with-orange, contact shadows
present but soft. Next art pass: procedural vein network on `wet_leaf`, darker
carapace with an orange marginal line, serrated blade edge.

**C2 link (public):** https://drive.google.com/file/d/1zFtpz3oRvvM7YRRY-BwiHNtSQF28uihT/view


---

## Sprint 2, first pass — the creature (2026-12-04)

What changed in the asset layer:

| Change | Why |
|---|---|
| `margin_attribute()` + rim shader on `chitin()` | the orange marginal line is the one warm colour on a near-black animal; it is now painted from a per-vertex mask built off the real silhouette (lateral-facing normals, |x| 2.62–3.02, elytra Y span), not a guessed gradient |
| striae grooves in the cuticle | longitudinal grooves catch raking light — that is what reads as carapace rather than resin |
| darker body: `light=(0.055, 0.030, 0.010)` | it was olive-tan; a bombardier is near-black with a warm rim |
| vein network in `wet_leaf()` | midrib ridge + lattice at ~45° to it + edge fade + per-leaf colour variation via Object Info Random |
| serrated blade margin | `half *= 1 + 0.055 sin(46 v + seed)` — stops leaves reading as lozenges |
| `world_shell()` + bowl ground + backdrop wall | a macro set is a tray, not a landscape: the frame must end in leaves or darkness, never on a horizon line |
| foreground occlusion blade at ~5 mm from the lens | parallax + hides the set edge |
| S01 lens 78 → **30 mm**, radius 26 → 17.5 | doctrine: macro is a wide-shot discipline; the animal should be small in its world |
| S02 lens 105 → **55 mm**, moved to the lit flank | the rim light now hits the marginal line instead of the shadow side |

Stills: `media_tmp/creature_test_s01.png`, `media_tmp/creature_test_s02.png` (960×540
plates through the film finish).

Still wrong, next pass: the pronotum reads as a sack (needs a real sculpt pass on
the body SDF), legs are too thin at the joints, the eyes are not reading, and the
ground is muddy-flat — it needs a moisture/detritus layer.
