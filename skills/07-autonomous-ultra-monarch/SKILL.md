---
name: 07-autonomous-ultra-monarch
description: Kinetic-cinema and physics pass for a sequence: camera as narrator, Newtonian impact, real shutter motion blur, 3-layer binaural Foley at -14 LUFS. Use when a cut looks flat or floaty.
metadata:
  status: prose-only
---

# Stage 07 — V17 "Autonomous Ultra Monarch" Kinetic Cinema, Physics & Eargasm SFX (`SKILL.md`)

> **Benchmark Standard:** Every shot produced in `Monarch.studio` must go beyond static photorealism into **hypnotic viewer retention** — where the camera acts as an active physical narrator, every impact obeys Newton's 3rd Law, every moving frame renders real Cycles 3D shutter motion blur + linear optical halation, and every micro-action is paired with 3-layer binaural Foley mastered via Spotify `pedalboard` to `-14.0 LUFS`.

---

## 1. Retention Pacing & "Camera as Active Narrator" Laws

1. **Zero Static Shots `> 2.5 Seconds`:**
   - Never hold a single slow camera drift for `5–6+` seconds. Subdivide action sequences into kinetic micro-shots averaging **`1.7s – 2.4s`** (`24–30 cuts/min`), locked to the exact millisecond onset of spoken VoiceOver phrases.
   - Start Frame `0` **in motion** (mid-glide through foreground bokeh motes or mid-push) — never from a dead stop.
2. **Zack-D Continuous Pass-Through Macro Dives:**
   - When transitioning from external anatomy/scale into microscopic mechanisms, accelerate the camera exponentially (`u^2.4`) straight into the physical seam/gap (`distance -> 0.4mm`) with wide-lens velocity coupling + radial whip-zoom blur so the viewer feels physically pulled *inside* the subject.
3. **Second-Order Dynamics (`cinema_camera_rig.SecondOrderDynamics`) & Post-Aim FBM Shake:**
   - Drive camera follow, orbital settles, and secondary appendages (antennae, wings, suspension) with `SecondOrderDynamics(f, zeta, r)`.
   - **CRITICAL BLENDER GOTCHA:** Never put noise/shake before a `Track To` constraint (`Track To` overwrites rotational keyframes!). Always compute look-at orientation first (`aim_camera_with_shake`), apply 3-octave FBM handheld drift + quadratic impact `trauma^2` rotation *after* aiming, and call `eul.make_compatible(prev_euler)` across frames so `360°` Euler wraps never corrupt Cycles shutter motion blur.
4. **Velocity-Coupled FOV & Native Cycles 3D Shutter Motion Blur:**
   - Couple 3D speed `v(t)` to focal length (`lens = base_lens - k * (v / v_max)`, e.g. `46mm -> 20mm` during a `400 G` FPV chase).
   - Pre-bake F-curve keyframes (`f_start - 1 .. f_end + 1`) via `bake_shot_fcurves_and_render` and enable `scene.render.use_motion_blur = True` (`motion_blur_shutter = 0.24..0.30`).
   - **CRITICAL OIDN MOTION-BLUR RULE:** When `use_motion_blur = True`, set `scene.cycles.denoising_input_passes = "RGB_ALBEDO"` and `denoising_prefilter = "FAST"` (NOT `"RGB_ALBEDO_NORMAL"`, because unblurred surface normal passes create edge stipple on fast motion-blurred silhouettes at `5–6 spp`).

---

## 2. Biomechanical Action-Reaction Physics (`biomech_physics.py`) + Simulated Catapults (`latch_spring.py`)

1. **Newton's 3rd Law Recoil (`damped_recoil_spring`):**
   - Nothing launches from a frozen statue-like floor or leaf. Whenever a character/mechanism fires or lands, deflect and oscillate the supporting leaf/branch/chassis (`-A * exp(-zeta*w*t) * sin(w_d*t)`).
2. **Secondary Micro-Matter (`eval_ballistic_droplet` & `create_macro_pollen_motes`):**
   - Scatter resting dewdrops, dust, or sparks into ballistic parabolic arcs (`z0 + vz*t - 0.5*g*t^2`) with Rayleigh capillary oscillation at the exact frame of detonation.
   - Populate macro scenes with 3D floating golden-hour pollen motes (`Emission` spheres in shallow `f/0.48..0.62` DOF) for organic foreground/background optical bokeh and velocity light trails.
3. **Launches come from the latch, not from a curve (`latch_spring.py`, `17.5.0`):**
   - Build every jump from `simulate_catapult(CatapultParams(...))` and sample it with `bake_curves(fps, frames)`. The returned `theta/omega/accel_g/vel` arrays are your F-curves; nothing is eyeballed.
   - Gate it: `scripts/verify_physics_gate.py`. Bands: `300–500 G`, `0.4–1.2 ms`, `1–4 m/s`; latch must not leak before release. Measured reference: `418 G`, `0.56 ms`, `1.46 m/s`, `25%` energy transfer.
   - Tune `k` (stiffness) and `damping` until the gate passes — not until the frame looks fast. If the picture and the physics disagree, the picture is wrong.
   - Yaw: geared release (`30 us`) gives `3.6 deg`, gearless (`300 us`) gives `35.8 deg`. That ratio is what makes the "threw away its gears" beat legible.

4. **C1 Bullet-Time Speed Ramping (`speed_ramp_progress`):**
   - Enter fast (`180%`), drop into `25%` bullet-time right at the mechanical mesh / apex / failure moment so the viewer's eye registers every tooth, then snap out crisp.

---

## 3. Linear Optical Halation & Power-Word Typography (`retention_compositor.py`)

1. **Blender 4.5 Native 32-Bit Optical Compositor:**
   - Wire `setup_blender45_optical_compositor(scene)` (`CompositorNodeGlare` `FOG_GLOW` + `CompositorNodeLensdist` micro dispersion) so specular highlights on gold gears, ruby jewels, cyan resilin, and trajectory arcs bloom organically in linear light before AgX tone mapping.
2. **Power-Word Highlighted Captions (`draw_power_word_subtitle`):**
   - Highlight 1–2 narrative **Power Words** per phrase in contextual cinema accents (`gold`, `cyan`, `coral`) with subtle onset pop while keeping 100% ASCII Tofu-free sanitation.

---

## 4. Psychoacoustic "Eargasm" Sound Architecture (`eargasm_sfx_engine.py`)

1. **Pure Studio-Dry VoiceOver Alignment (`align_dry_vo_to_reference`):**
   - Cross-correlate raw VO phrases to sub-millisecond accuracy (`48 kHz` 64-bit float) so every cut and Foley transient hits exact syllable boundaries with zero legacy muddiness.
2. **3-Layer Procedural Physical Foley (`Attack + Body + Tail + tanh`):**
   - Synthesize distinct material timbres: `4.4 kHz + 11.7 kHz` metallic horology ticks vs `3.1 kHz` warm sclerotized chitin clicks vs `58->23 Hz` sub-punch + `78 Hz` leaf-twang + `5–8 kHz` water-droplet scatter. Always apply `±7%` pitch/gain humanization.
3. **Pre-Impact Sub-Vacuum (`build_cinematic_tension_bed`):**
   - Suck the ambient underscore down `-18 dB` for `180–280 ms` immediately before major launches or failures so the subsequent `0 dBFS` transient hits with maximum psychoacoustic contrast.
4. **Binaural Doppler & Spotify `pedalboard` `-14.0 LUFS` Master (`master_v17_soundtrack`):**
   - Pan moving objects across stereo azimuth (`pan_stereo`) with moving-window band-pass Doppler (`280 Hz -> 2250 Hz -> 340 Hz`), apply voice-presence sidechain ducking (`-3.2 dB` SFX / `-5.5 dB` bed during speech), and master through `pedalboard` + `pyloudnorm` to **`-14.0 LUFS` / `-1.0 dBTP`**.
