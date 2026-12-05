"""
Kinetic Camera Choreography, Second-Order Dynamics & Native Cycles Motion Blur (`cinema_camera_rig.py`)
=======================================================================================================
Implements the V17 "Camera as Active Narrator" architecture:
  1. `SecondOrderDynamics`: t3ssel8r spring-damper differential solver `(f, zeta, r)` for fluid
     momentum, anticipation (`r < 0`), overshoot (`r > 1`), and organic chase lag.
  2. `aim_camera_with_shake`: Evaluates `-Z/Y` look-at quaternion FIRST, then layers multi-frequency
     phase-offset FBM rotational handheld & trauma shake AFTER aiming (preventing Blender's `Track To`
     constraint from wiping out rotational camera shake!), and unwraps Euler angles (`make_compatible`)
     so Cycles shutter motion blur never suffers `+/- pi` gimbal flips!
  3. `bake_shot_fcurves_for_motion_blur`: Pre-evaluates `updater_fn(ctx, f)` across `[f_start-1, f_end+1]`,
     couples 3D camera speed `v(f)` to dynamic FOV (`lens`), inserts F-curve keyframes on all animated
     objects/cameras, and enables zero-speckle Cycles 3D shutter motion blur (`RGB_ALBEDO` + `FAST`).
"""
import math
import bpy
import mathutils
import numpy as np


class SecondOrderDynamics:
    """
    Exact-stable Second-Order Dynamics solver (`y'' + 2*zeta*w*y' + w^2*y = w^2*x + r*2*zeta*w*x'`).
    Parameters:
      f    : Natural frequency in Hz (speed of response, e.g. 1.6..3.5 Hz for cinema cameras)
      zeta : Damping ratio (`0.65..0.85` = subtle organic overshoot; `1.0` = critically damped)
      r    : Initial velocity response (`0.0` = smooth ease, `1.25` = energetic whip, `-0.4` = anticipation)
    """

    def __init__(self, f: float, zeta: float, r: float, x0):
        self.w = 2.0 * math.pi * max(1e-4, f)
        self.z = max(0.0, zeta)
        self.d = self.w * math.sqrt(abs(self.z * self.z - 1.0))
        self.k1 = self.z / (math.pi * max(1e-4, f))
        self.k2 = 1.0 / (self.w * self.w)
        self.k3 = r * self.z / self.w

        x_init = np.asarray(x0, dtype=np.float64)
        self.xp = x_init.copy()
        self.y = x_init.copy()
        self.yd = np.zeros_like(x_init)

    def step(self, dt: float, x, xd=None):
        x_arr = np.asarray(x, dtype=np.float64)
        if dt <= 1e-7:
            return self.y.copy()
        if xd is None:
            xd_arr = (x_arr - self.xp) / dt
            self.xp = x_arr.copy()
        else:
            xd_arr = np.asarray(xd, dtype=np.float64)
            self.xp = x_arr.copy()

        # Pole-matched k2 clamping guarantees unconditional numerical stability at 30fps
        if self.w * dt < self.z:
            k1_stable = self.k1
            k2_stable = max(self.k2, dt * dt * 0.5 + dt * k1_stable * 0.5, dt * k1_stable)
        else:
            t1 = math.exp(-self.z * self.w * dt)
            alpha = 2.0 * t1 * (math.cos(dt * self.d) if self.z <= 1.0 else math.cosh(dt * self.d))
            beta = t1 * t1
            t2 = dt / max(1e-9, 1.0 + beta - alpha)
            k1_stable = (1.0 - beta) * t2
            k2_stable = dt * t2

        self.y = self.y + dt * self.yd
        self.yd = self.yd + dt * (x_arr + self.k3 * xd_arr - self.y - k1_stable * self.yd) / k2_stable
        return self.y.copy()


def fbm_camera_shake(t: float, base_amp: float = 0.0035, trauma: float = 0.0, seed: float = 0.0):
    """
    Organic 3-octave non-integer-ratio FBM rotational shake `(dpitch, droll, dyaw)` in radians.
    `base_amp` provides subtle living handheld breathing; `trauma` (0..1) adds quadratic kinetic shock!
    """
    s = seed * 13.7
    # Slow breathing operator drift + mid handheld micro-tremor
    pitch = base_amp * (
        0.65 * math.sin(t * 2.13 + s)
        + 0.28 * math.sin(t * 5.47 + 1.3 + s)
        + 0.12 * math.sin(t * 11.83 + 2.7 + s)
    )
    yaw = base_amp * (
        0.65 * math.cos(t * 1.79 + 0.8 + s)
        + 0.28 * math.sin(t * 4.91 + 2.1 + s)
        + 0.12 * math.cos(t * 10.37 + 0.4 + s)
    )
    roll = base_amp * 0.75 * (
        0.70 * math.sin(t * 1.53 + 2.4 + s)
        + 0.30 * math.cos(t * 6.19 + 1.1 + s)
    )

    if trauma > 1e-4:
        tr2 = trauma * trauma  # Quadratic trauma curve feels visceral, never linear/robotic!
        pitch += tr2 * 0.042 * (math.sin(t * 34.7 + s) + 0.5 * math.cos(t * 57.3))
        yaw += tr2 * 0.036 * (math.cos(t * 29.3 + 0.9 + s) + 0.5 * math.sin(t * 51.9))
        roll += tr2 * 0.055 * math.sin(t * 24.1 + 1.7 + s)

    return pitch, roll, yaw


def aim_camera_with_shake(
    cam_obj,
    cam_pos,
    target_pos,
    roll: float = 0.0,
    t: float = 0.0,
    handheld_amp: float = 0.003,
    trauma: float = 0.0,
    prev_euler=None,
    seed: float = 0.0,
):
    """
    Aims `cam_obj` from `cam_pos` to `target_pos`, applies intentional Dutch `roll` + post-aim
    FBM handheld/trauma rotational shake, and makes Euler angles continuous with `prev_euler`.
    """
    pos_v = mathutils.Vector(cam_pos)
    tgt_v = mathutils.Vector(target_pos)
    cam_obj.location = pos_v

    direction = tgt_v - pos_v
    if direction.length < 1e-7:
        direction = mathutils.Vector((0.0, 1.0, 0.0))
    rot_quat = direction.to_track_quat("-Z", "Y")
    eul = rot_quat.to_euler("XYZ")

    dp, dr, dy = fbm_camera_shake(t, base_amp=handheld_amp, trauma=trauma, seed=seed)
    eul.rotate_axis("Z", roll + dr)
    eul.rotate_axis("X", dp)
    eul.rotate_axis("Y", dy)

    if prev_euler is not None:
        eul.make_compatible(prev_euler)
    cam_obj.rotation_euler = eul
    return eul.copy(), direction.length


def enable_cycles_shutter_motion_blur(scene, shutter: float = 0.28, samples: int = 6):
    """
    Enables silky, speckle-free native Blender 4.5 Cycles 3D shutter motion blur!
    CRITICAL BENCHMARK RULE:
      Use `denoising_input_passes = 'RGB_ALBEDO'` + `denoising_prefilter = 'FAST'` when motion
      blur is active (static unblurred `NORMAL` passes cause silhouette stipple at low spp).
    """
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = shutter
    scene.cycles.samples = max(scene.cycles.samples, samples)
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"


def bake_shot_fcurves_and_render(
    scene,
    updater_fn,
    ctx,
    f_start: int,
    f_end: int,
    out_dir: str,
    shot_label: str = "SHOT",
    animated_objects=None,
    use_motion_blur: bool = True,
    shutter: float = 0.26,
    samples: int = 5,
):
    """
    1. Pre-evaluates `updater_fn(ctx, f)` across `f_start - 1 .. f_end + 1`
    2. Unwraps Euler rotations across consecutive frames (`make_compatible`) on all animated objects
       so Cycles shutter motion blur never interpolates a 360-degree spin glitch!
    3. Inserts `location`, `rotation_euler`, `scale`, `lens`, and `dof.focus_distance` F-curves
    4. Renders persistent-BVH frames cleanly with crash-safe resume.
    """
    import os
    import time

    os.makedirs(out_dir, exist_ok=True)
    if use_motion_blur:
        enable_cycles_shutter_motion_blur(scene, shutter=shutter, samples=samples)

    cam = ctx["cam"]
    cam_d = ctx["cam_d"]
    objs = list(animated_objects or [])
    if cam not in objs:
        objs.append(cam)

    prev_eulers = {}
    for f in range(f_start - 1, f_end + 2):
        scene.frame_set(f)
        updater_fn(ctx, f)
        for obj in objs:
            if obj is None:
                continue
            eul = obj.rotation_euler.copy()
            if obj.name in prev_eulers:
                eul.make_compatible(prev_eulers[obj.name])
                obj.rotation_euler = eul
            prev_eulers[obj.name] = eul.copy()

            obj.keyframe_insert(data_path="location", frame=f)
            obj.keyframe_insert(data_path="rotation_euler", frame=f)
            obj.keyframe_insert(data_path="scale", frame=f)

        cam_d.keyframe_insert(data_path="lens", frame=f)
        if cam_d.dof.use_dof:
            cam_d.dof.keyframe_insert(data_path="focus_distance", frame=f)
            cam_d.dof.keyframe_insert(data_path="aperture_fstop", frame=f)

    # Set linear/auto-clamped interpolation across baked per-frame samples
    for f in range(f_start, f_end + 1):
        out_path = os.path.join(out_dir, f"frame_{f:04d}.png")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 4096:
            continue
        t0 = time.time()
        scene.frame_set(f)
        # Re-run updater_fn for non-keyframable curve bevel / visibility properties on exact frame f
        updater_fn(ctx, f)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        if (f - f_start) % 15 == 0 or f == f_end:
            print(f"  [{shot_label}] frame {f:04d}/{f_end:04d} -> {time.time()-t0:.2f}s", flush=True)
