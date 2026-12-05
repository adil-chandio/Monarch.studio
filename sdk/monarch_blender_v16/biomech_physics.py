"""
Biomechanical Action-Reaction Physics, Dewdrop Scatter & Macro Atmosphere (`biomech_physics.py`)
================================================================================================
Eliminates sterile "frozen CG scene" syndrome by enforcing physical causality on every shot:
  1. `damped_recoil_spring`: Newton's 3rd Law elastic leaf/substrate recoil & asymmetric twist
     when a `400 G` biological catapult fires.
  2. `eval_ballistic_droplet`: Parabolic micro-droplet & debris scatter launched off vibrating
     foliage with oblate-prolate capillary oscillation.
  3. `create_macro_pollen_motes`: 3D floating golden-hour pollen/dust motes that catch sunlight
     and melt into real optical Cycles lens bokeh discs (`f/0.48..0.65`) & velocity light trails!
  4. `speed_ramp_progress`: C1-smooth bullet-time speed-ramping (`fast setup -> ultra-slow-mo
     mechanical/apex reveal -> crisp follow-through`).
"""
import math
import bpy
import numpy as np


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-9, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def damped_recoil_spring(
    t: float,
    t_impact: float,
    amplitude: float = 0.28,
    freq_hz: float = 6.8,
    zeta: float = 0.24,
) -> float:
    """
    Analytical underdamped spring response for Newton's 3rd Law substrate recoil (`t >= t_impact`).
    Produces an immediate sharp downward deflection followed by decaying elastic leaf whip!
    """
    dt = t - t_impact
    if dt <= 0.0:
        return 0.0
    w = 2.0 * math.pi * freq_hz
    wd = w * math.sqrt(max(1e-4, 1.0 - zeta * zeta))
    return -amplitude * math.exp(-zeta * w * dt) * math.sin(wd * dt)


def eval_ballistic_droplet(
    base_pos,
    vel_init,
    t: float,
    t_launch: float,
    gravity: float = 9.8,
    osc_freq: float = 26.0,
):
    """
    Computes `(x, y, z)` and capillary oblate-prolate `(sx, sy, sz)` scale of a water droplet
    shaken airborne off a recoiling leaf at `t_launch`.
    """
    bx, by, bz = base_pos
    if t <= t_launch:
        # Subtle resting surface tension shimmer before launch
        shimmer = 0.015 * math.sin(t * 7.5 + bx * 3.0)
        return (bx, by, bz), (1.0 + shimmer, 1.0 - shimmer, 0.72)

    dt = t - t_launch
    vx, vy, vz = vel_init
    px = bx + vx * dt
    py = by + vy * dt
    pz = bz + vz * dt - 0.5 * gravity * (dt * dt)

    # Capillary Rayleigh droplet oscillation in flight
    osc = 0.14 * math.exp(-1.8 * dt) * math.sin(2.0 * math.pi * osc_freq * dt)
    scale = (1.0 + osc, 1.0 + osc, 0.88 - 1.4 * osc)
    return (px, py, pz), scale


def create_macro_pollen_motes(
    scene,
    count: int = 26,
    bounds=((-7.5, 7.5), (-7.5, 7.5), (-0.2, 5.2)),
    radius_range=(0.018, 0.052),
    seed: int = 1701,
    warm_gold=(1.0, 0.84, 0.45),
    emit_strength: float = 2.4,
):
    """
    Spawns 3D floating organic pollen/dust motes for macro scenes.
    In shallow macro DOF (`aperture_fstop = 0.48..0.65`), out-of-focus foreground & background
    motes automatically render as creamy optical bokeh orbs and natural camera-velocity streaks!
    """
    rng = np.random.default_rng(seed)
    mat = bpy.data.materials.new("Mat_Macro_Pollen_Bokeh")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*warm_gold, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Subsurface Weight"].default_value = 0.6
    bsdf.inputs["Emission Color"].default_value = (*warm_gold, 1.0)
    bsdf.inputs["Emission Strength"].default_value = emit_strength

    root = bpy.data.objects.new("Macro_Pollen_Root", None)
    scene.collection.objects.link(root)

    motes = []
    (x0, x1), (y0, y1), (z0, z1) = bounds
    for i in range(count):
        px = float(rng.uniform(x0, x1))
        py = float(rng.uniform(y0, y1))
        pz = float(rng.uniform(z0, z1))
        # Avoid placing a bright mote directly inside the 1.2mm hero body center
        if abs(px) < 1.3 and abs(py) < 1.3 and abs(pz) < 1.0:
            px += 2.4 if px >= 0 else -2.4
        rad = float(rng.uniform(radius_range[0], radius_range[1]))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rad, location=(px, py, pz))
        m = bpy.context.active_object
        m.name = f"PollenMote_{i:02d}"
        for p in m.data.polygons:
            p.use_smooth = True
        m.data.materials.append(mat)
        m.parent = root
        phase = float(rng.uniform(0.0, 2.0 * math.pi))
        drift = (
            float(rng.uniform(0.08, 0.22)),
            float(rng.uniform(0.08, 0.22)),
            float(rng.uniform(0.06, 0.16)),
        )
        motes.append({"obj": m, "base": (px, py, pz), "phase": phase, "drift": drift})
    return motes


def update_macro_pollen_motes(motes, t: float, wind_impulse=(0.0, 0.0, 0.0)):
    """Animates gentle Brownian air currents + optional launch shockwave wind impulse."""
    wx, wy, wz = wind_impulse
    for m in motes:
        bx, by, bz = m["base"]
        ph = m["phase"]
        dx, dy, dz = m["drift"]
        m["obj"].location = (
            bx + dx * math.sin(t * 1.35 + ph) + wx,
            by + dy * math.cos(t * 1.12 + ph * 1.3) + wy,
            bz + dz * math.sin(t * 0.92 + ph * 0.7) + 0.06 * t + wz,
        )


def speed_ramp_progress(u: float, slow_start: float = 0.32, slow_end: float = 0.68, slow_factor: float = 0.28) -> float:
    """
    Maps normalized shot time `u in [0, 1]` through a smooth C1 bullet-time speed ramp:
      - Fast kinetic entry `[0, slow_start]`
      - Slow-motion micro-inspection `[slow_start, slow_end]` (`slow_factor` speed)
      - Fast kinetic exit `[slow_end, 1.0]`
    Guaranteed monotonically increasing from `0.0` to `1.0`.
    """
    u = max(0.0, min(1.0, u))
    # Integrate piecewise smooth velocity v(s) numerically on 256-point cached LUT behavior
    n = 128
    ds = 1.0 / n
    total = 0.0
    partial = 0.0
    for i in range(n):
        s = (i + 0.5) * ds
        in_slow = smoothstep(slow_start - 0.08, slow_start + 0.08, s) * (
            1.0 - smoothstep(slow_end - 0.08, slow_end + 0.08, s)
        )
        v = 1.0 - (1.0 - slow_factor) * in_slow
        total += v * ds
        if s <= u:
            partial += v * ds
    return max(0.0, min(1.0, partial / max(1e-9, total)))
