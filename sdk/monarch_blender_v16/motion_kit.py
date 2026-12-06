"""Kinetic camera movement — the fix for "it looks like a still".

The first Act II pass keyframed a 6 % dolly over a ten-second shot on a subject
that did not move. Every frame was a photograph of the previous frame: correct
plates, dead film. This module replaces that with the camera grammar the V17
planthopper pilot already used and that the fast-lane rewrite had dropped:

  * a real orbit — azimuth sweeps 14-26 degrees, so the parallax between the
    tanks, the valve and the chamber changes across the shot
  * a crane — elevation and radius both move, never a single axis
  * a settle — cubic ease with a small overshoot that dies out, so the move
    lands instead of stopping dead
  * handheld — fbm shake at 0.1-0.2 % of the camera distance, scaled up by a
    trauma value when something in the shot has just gone off
  * roll — up to 1.8 degrees, the cheapest thing that makes a frame feel filmed
  * a focus pull — the focal plane travels during the shot

All of it is baked to per-frame keys, because the engines render stills and
never step a simulation.
"""
from __future__ import annotations

import math

from mathutils import Euler, Vector


def _ease(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def _ease_out_back(t: float, overshoot: float = 0.06) -> float:
    """Land the move: overshoot slightly, then settle inside the last 20 %."""
    if t < 0.8:
        return _ease(t / 0.8) * (1.0 + overshoot)
    u = (t - 0.8) / 0.2
    return 1.0 + overshoot * (1.0 - _ease(u))


def fbm(t: float, seed: float = 0.0) -> float:
    """Cheap value noise in [-1, 1]: three incommensurate sines beat Perlin here."""
    return (0.55 * math.sin(t * 1.7 + seed * 3.1)
            + 0.30 * math.sin(t * 3.9 + seed * 7.7)
            + 0.15 * math.sin(t * 8.3 + seed * 1.3))


def spherical(target: Vector, az_deg: float, el_deg: float, radius: float) -> Vector:
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    return target + Vector((math.cos(el) * math.cos(az),
                            math.cos(el) * math.sin(az),
                            math.sin(el))) * radius


def kinetic_camera(cam, target, frames, *, az=(100.0, 118.0), el=(26.0, 20.0),
                   radius=(18.0, 13.5), roll=(0.0, 1.2), shake=0.0016,
                   trauma=None, focus=None, lens=None, fps=24, seed=5.0):
    """Bake an orbit + crane + settle + shake + focus pull onto `cam`.

    trauma: optional (t0, t1) window where the shake amplitude is multiplied by 4,
            used for the moment a pulse actually fires.
    focus:  optional (d0, d1) focal distance in metres; None keeps DOF as built.
    lens:   optional (l0, l1) focal length ramp.
    """
    target = Vector(target)
    n = len(frames)
    t0, t1 = (trauma if trauma else (None, None))

    for i, f in enumerate(frames):
        t = i / max(n - 1, 1)
        e = _ease_out_back(t, 0.05)
        es = _ease(t)

        az_v = az[0] + (az[1] - az[0]) * e
        el_v = el[0] + (el[1] - el[0]) * es
        r_v = radius[0] + (radius[1] - radius[0]) * e

        pos = spherical(target, az_v, el_v, r_v)

        amp = shake * r_v
        if t0 is not None and t0 <= t <= t1:
            amp *= 4.0
        tt = i / fps
        pos += Vector((fbm(tt * 0.9, seed), fbm(tt * 0.8, seed + 2.0),
                       fbm(tt * 1.1, seed + 4.0))) * amp

        cam.location = pos
        cam.keyframe_insert("location", frame=f)

        # aim with the same sway, then roll
        look = target + Vector((fbm(tt * 0.6, seed + 9.0) * 0.02 * r_v,
                                fbm(tt * 0.55, seed + 11.0) * 0.02 * r_v,
                                fbm(tt * 0.7, seed + 13.0) * 0.015 * r_v))
        quat = (look - pos).to_track_quat("-Z", "Y")
        eul = quat.to_euler()
        eul.rotate_axis("Z", math.radians(roll[0] + (roll[1] - roll[0]) * es))
        cam.rotation_euler = eul
        cam.keyframe_insert("rotation_euler", frame=f)

        if focus is not None and cam.data.dof.use_dof:
            cam.data.dof.focus_distance = focus[0] + (focus[1] - focus[0]) * es
            cam.data.dof.keyframe_insert("focus_distance", frame=f)

        if lens is not None:
            cam.data.lens = lens[0] + (lens[1] - lens[0]) * es
            cam.data.keyframe_insert("lens", frame=f)


def tracks_from_cam(loc, look):
    """Turn a build-time static camera into (target, az, el, radius) so a shot can
    keep its studied framing and still get a move."""
    loc = Vector(loc)
    look = Vector(look)
    v = loc - look
    r = v.length
    az = math.degrees(math.atan2(v.y, v.x))
    el = math.degrees(math.asin(max(-1.0, min(1.0, v.z / max(r, 1e-6)))))
    return look, az, el, r
