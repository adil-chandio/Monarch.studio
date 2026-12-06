"""
Monarch Studio V17 ("Autonomous Ultra Monarch") — Headless Blender 4.5 LTS (`CYCLES` + `OIDN`) SDK
==================================================================================================
Reusable cinema-grade building blocks for National Geographic / IMAX / Viral 3D Retention films:
  - `sculpt_sdf`: Watertight Marching-Cubes SDF organic & micro-mechanical sculpting
  - `cycles_materials`: Zero-ray-explosion Burley SSS chitin, compound eyes, false-color SEM shaders
  - `scene_and_optics`: Headless CPU Cycles + OIDN config, HDRI IBL, mm-scale DOF, glTF sanitizer
  - `imax_compositor`: 1080x1920 Lanczos + CAS finishing, Tofu-free HUD, float-safe FFmpeg encode
  - `cinema_camera_rig` (V17): SecondOrderDynamics spring camera, post-aim FBM shake, Euler unwrap,
    velocity-coupled wide-lens warp, and native Cycles 3D shutter motion blur F-curve baker
  - `biomech_physics` (V17): Newton-3rd-law damped spring leaf recoil, ballistic dewdrop scatter,
    3D macro bokeh pollen motes, and C1-continuous bullet-time speed-ramp curves
  - `latch_spring` (V17.5): simulated trochanteral latch + torsional spring + body reaction
    (418 G peak, 0.56 ms stroke, 1.46 m/s takeoff), trochanteral-gear yaw model (3.6 deg geared
    vs 35.8 deg gearless), and F-curve baker for Blender launches
  - `eargasm_sfx_engine` (V17.1): Sub-ms dry VO phrase aligner, Velvet ASMR organic Foley suite
    (warm 42-1,150 Hz rosewood/water/silk/sub-heartbeat resonances, zero 3-7 kHz harshness),
    binaural Haas ITD panning, hypnotic D-Dorian warm pad, sidechain ducking, and Spotify
    `pedalboard` + `pyloudnorm` (-14.0 LUFS / -1.0 dBTP) studio mastering
  - `leg_ik` (V18): analytic two-bone IK, world-locked plant contact (0.000 mm slide),
    swing arcs, knee-pole inversion guard, and F-curve baking for walk cycles
  - `multi_aspect` (V18): subject-aware reframing to 9:16 / 16:9 / 1:1 / 4:5 with an
    energy-retention score, a no-upscale rule, and a "render it wider instead" verdict
  - `retention_compositor` (V17.1): Blender 4.5 linear `CompositorNodeGlare` + `Lensdist` halation,
    kinetic whip-zoom/flash transitions, and Clean-Screen Word-Synced Karaoke-Spring Kinetic
    Typography (`build_viral_kinetic_cards` + `composite_viral_kinetic_captions`, zero HUD clutter)
  - `series` (V18.1): season model — one shared identity plus one escalating quantity, with
    per-episode one_image / motif / new_cost / rhythm; every episode must pay a new price
    for the new scale. Gate: `scripts/verify_series_gate.py` (9 negative cases),
    production queue: `monarch season films/season.json`
  - `render_backend` (V18.2): device probe, deterministic Cycles configuration, GPU
    readiness blockers/warnings, and SSIM + tone + speed parity so a fast frame that
    integrates light differently cannot pass as "the same frame"

Distribution (18.3.0)
---------------------
- `distribution` — `build_package` (per-platform metadata, shorts cut commands,
  16:9 thumbnail derive, checksums), `compliance` (published limits as data),
  `verify_package`, and `provenance`: every thumbnail must be a frame of the shipped
  master, proven by decoding the MP4 and matching at 96px inside a +-0.5 s window
"""

__version__ = "18.3.0"
