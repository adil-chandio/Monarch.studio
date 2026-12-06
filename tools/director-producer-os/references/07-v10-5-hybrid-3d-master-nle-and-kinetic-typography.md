# 07 — V10.5 God-Level Hybrid 3D + Autonomous Master NLE + Box-Free Luxury Kinetic Typography

> **Canonical Reference Production:** `projects/extinct-yukon-wolf-pup-v8/` (Zhùr `YG 605.1`, `1080×1920`, `37.50s` / `1,125f`, `6/6` Forensic `pytest` PASSED)
> **Reusable SDK Modules:**
> - `tools/monarch-v6-imax-sdk/core/nle_compositor_v10_sdk.js` (`createGodLevelNleCompositorV10`)
> - `tools/monarch-v6-imax-sdk/core/kinetic_typography_v10_sdk.js` (`loadLuxuryKineticFonts`, `buildKineticBeatsFromSpecs`, `drawKineticTypographyV10`, `warpBulletTimeFrame`, `sampleSubframeRigidBody`)
> - `tools/monarch-v6-imax-sdk/python/word_aligner_v10.py` (`align_words_in_vo_clip`, `compute_frame_audio_envelopes`, `apply_burial_lowpass_sweep`)

---

## 1. THE V10.5 ZERO-BOX PURE CINEMA LAW (NON-NEGOTIABLE FOR `9:16` SHORTS!)

Cluttered rectangular HUD boxes at the top, middle, and bottom of a vertical `9:16` screen (`roundRect` specimen banners, top dashboard charts, floating callout boxes, black top/bottom scope letterbox bars, and bottom dark caption boxes with little `[STAGE]` tabs) look like corporate software widgets — **they suffocate 3D cinema and destroy mobile viewer retention**.

Every V10.5 `9:16` Short MUST obey the **Zero-Box Pure Cinema Law**:
1. **ZERO Top Dashboard / Banner Boxes:** Let the full `1080×1920` 3D sky, ice, water, architecture, or volumetric lighting breathe edge-to-edge (`uScopeBarH = 0.0`).
2. **ZERO Middle Rectangular Callout Boxes:** Never cover hero 3D subjects or monumental background typography with dark rectangular tag boxes. When microscopic magnification is needed, use the pure refractive glass **GPU Optical Magnifier Loupe** (`uLoupeStrength`, `nle_compositor_v10_sdk.js`) with zero pill box underneath.
3. **ZERO Bottom Caption Containers or Heading Tabs:** Never trap spoken captions inside a dark rectangle or attach `[STAGE]` box-heading tabs. Use **Box-Free Floating Luxury Kinetic Typography** (`drawKineticTypographyV10`) backed only by an invisible, soft optical lower-third lens feather (`uCaptionScrim` in `nle_compositor_v10_sdk.js`).

---

## 2. BOX-FREE MULTI-FONT LUXURY KINETIC TYPOGRAPHY (`kinetic_typography_v10_sdk.js`)

Instead of static pre-rendered sentences sitting inside a box:
1. **3-Font Editorial Hierarchy (`loadLuxuryKineticFonts`):**
   - **Setup / Connector Words (`SETUP`):** `Montserrat 800 ExtraBold` uppercase (`~54px`) in crisp cinema ivory (`#FFFFFF -> #CBD5E1`).
   - **1.5× Hero Power Words (`HERO_GOLD`, `HERO_CYAN`, `HERO_EMBER`):** `Montserrat 900 Black Italic` (`80–96px`) in liquid 24K gold, glacial cryo-cyan, or molten ember gradients, paired with an **animated diagonal specular light-sheen** and a **sweeping tapered laser underline**.
   - **Emotional / Editorial Payoffs (`SERIF`):** `Playfair Display 700 Italic` (`72–84px`) in warm champagne pearl (`"years old."`, `"there."`, `"Yukon."`, `"in that den."`) — creating luxury geometric-sans + italic-serif contrast.
2. **Syllable-Locked Progressive Word Reveal (`align_words_in_vo_clip`):**
   - Unspoken future words stay **hidden** until `t >= word.t0 - 0.042s`, then materialize on-syllable via `springCriticallyDamped` (`scale: 0.72 -> 1.08 -> 1.0`, upward rise `+28px -> 0px`, `55ms` motion-blur ghost).
   - Pre-measure the full row width so already-spoken words in that `1–4` word beat remain rock-steady centered without jerking sideways as subsequent words pop in.
3. **Diegetic Word Physics (Replacing Dashboard Widgets with Pure Typography):**
   - **`CRUSH` (`"COLLAPSED."`):** Heavy downward gravity slam (`-48px -> 0px`) + damped `95 rad/s` seismic impact tremor.
   - **`STRIKE` (`"NOT BISON."`):**Sleek glowing crimson laser strike-through (`4.8px` core + `8px` dark halo) slicing diagonally across the ruled-out word `90ms` after arrival — delivering the scientific verdict in `0.2s` with zero top comparison boxes!

---

## 3. COMPLEMENTARY `tDepth`-OCCLUDED 3D MONUMENTAL SCULPTURE (ANTI-DUPLICATION LAW)

`createGodLevelNleCompositorV10` renders giant `Bebas Neue` (`230–268px`) monumental typography into the linear-light HDR scene using the WebGL2 hardware depth buffer (`tDepth`) so foreground 3D geometry (fur spines, flying mud clods, double-helix particles, wolves) **naturally occludes the letters** with `14%` optical rim light-wrap.

**Anti-Duplication Rule:** Never show the exact same word simultaneously in the 3D background sculpture AND the bottom kinetic caption (`SALMON` + `SALMON`). Instead, pair **complementary proof/context** in 3D space with the spoken word below:
- `3D: "57,000"` + Kinetic: `"FIFTY-SEVEN / THOUSAND"` -> `"years old."`
- `3D: "2016"` + Kinetic: `"FROZEN MUD."`
- `3D: "99.2%"` + Kinetic: `"WAS / SALMON,"` -> `"NOT BISON."`
- `3D: "EXTINCT"` + Kinetic: `"HER LINE / VANISHED."`
- `3D: "7 WEEKS"` + Kinetic: `"SHE WAS / ALONE"` -> `"in that den."`

---

## 4. DUAL-FBO GPU SEAM TRANSITIONS, MICRO-CT X-RAY & SUB-FRAME BULLET-TIME

1. **Dual-FBO Velocity-Matched Seam Transitions (`nle_compositor_v10_sdk.js`):**
   - Render outgoing `rtShotA` and incoming `rtShotB` simultaneously during `8–12` frame seam windows:
     - `mode 1`: `180°`-shutter directional Whip-Pan (`power4.in -> power4.out`, obeying the **Vector Law** — identical exit/entry sign!).
     - `mode 2`: Fincher Infinite Macro Radial Zoom-Through (`1.0 -> 2.35x` outgoing + `0.46 -> 1.0x` incoming — **Z Scale-Sign Law**!).
     - `mode 3`: Iris Silhouette Match-Morph (`S12 -> S13`).
     - `mode 4`: Tectonic Vertical / Diagonal Slam (`S04 -> S05`, `S09 -> S10`).
     - `mode 5`: Refractive Glacial Ice-Shard Cleave (`S10 -> S11`).
2. **Real-Time 3D Synchrotron Micro-CT X-Ray Peel:**
   - Use GLSL world-space Beer-Lambert + Fresnel radiographic windowing (`uXrayStrength`, `uAllowXray`) to peel outer skin/fur and expose internal skeletal/mechanical anatomy in real time without cutting away from the 3D specimen.
3. **Sub-Frame `240 Hz` Bullet-Time + `300%` Speed-Ramp Slam:**
   - Combine `warpBulletTimeFrame` with `sampleSubframeRigidBody` (`lerpVectors` + `slerpQuaternions`) so `cannon-es` rigid-body debris freezes smoothly in mid-air at `0.05×` speed during camera orbits before slamming back to real-time impact.
4. **Psychoacoustic Burial Muffle -> Dead-Vacuum Drop + GPU Audio Coupling:**
   - Sweep ambient stems down (`16 kHz -> 240 Hz`, `apply_burial_lowpass_sweep`) into a `<= -100 dBFS` digital vacuum right before the pivot word (`"Wait."`), and feed `compute_frame_audio_envelopes` (`[sub, trans]`) into both GLSL rim/bloom shaders and kinetic hero word pulses.
