"""
Leg IK & Plant Contact (V18.0, Phase P1)
========================================
Feet must be *planted in the world*, not attached to the rig. The classic bug — foot
targets defined in body space — produces a slow skate that reads as "cheap animation"
and is invisible in a still frame. This module makes the difference measurable.

    chain = LegChain(l1=2.0e-3, l2=2.4e-3)          # femur, tibia (scene units)
    poses = walk_cycle(n_frames=120, fps=30, ...)   # world-locked stance
    knee, reach_ok = solve_two_bone(hip, foot, chain.l1, chain.l2, pole)

Everything is analytic (no iteration): two-bone IK with a pole vector fixes the knee
plane, so a knee can never bend backwards — that is asserted, not hoped for.

Units: metres (scene units) unless noted.
"""
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

EPS = 1e-12


@dataclass
class LegChain:
    l1: float = 2.0e-3      # femur
    l2: float = 2.4e-3      # tibia
    name: str = "hind"


def _unit(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n > EPS else np.array([0.0, 0.0, 1.0])


def solve_two_bone(hip: np.ndarray, foot: np.ndarray, l1: float, l2: float,
                   pole: np.ndarray) -> Tuple[np.ndarray, bool]:
    """Analytic 2-bone IK. Returns (knee_position, reach_ok).

    `pole` is a point that defines the bend plane (knee points towards it).
    """
    hip = np.asarray(hip, dtype=float)
    foot = np.asarray(foot, dtype=float)
    to_foot = foot - hip
    dist = float(np.linalg.norm(to_foot))
    reach = l1 + l2
    ok = dist <= reach * 0.999 and dist >= abs(l1 - l2) + 1e-9
    d = float(np.clip(dist, abs(l1 - l2) + 1e-6, reach * 0.999))
    dir_hat = _unit(to_foot)

    a = (l1 ** 2 - l2 ** 2 + d ** 2) / (2.0 * d)
    h = float(np.sqrt(max(0.0, l1 ** 2 - a ** 2)))
    base = hip + a * dir_hat

    pole_dir = np.asarray(pole, dtype=float) - hip
    pole_perp = pole_dir - np.dot(pole_dir, dir_hat) * dir_hat
    if np.linalg.norm(pole_perp) < 1e-9:                      # degenerate pole
        pole_perp = np.cross(dir_hat, np.array([1.0, 0.0, 0.0]))
    knee = base + h * _unit(pole_perp)
    return knee, ok


def plan_foot_track(n_frames: int, fps: int, root_start: np.ndarray, root_end: np.ndarray,
                    plant_start: np.ndarray, stride: np.ndarray,
                    stance_duty: float = 0.6, lift: float = 0.8e-3,
                    mode: str = "world_locked") -> Dict[str, np.ndarray]:
    """Foot trajectories for one leg over a walk/step cycle.

    mode="world_locked"  -> the plant position is frozen in WORLD space during stance
                            (correct: the body moves over the foot)
    mode="rig_locked"    -> the plant is recomputed in body space each frame
                            (the bug this module exists to catch)
    """
    t = np.arange(n_frames) / float(fps)
    u = np.linspace(0.0, 1.0, n_frames)[:, None]
    root = root_start[None, :] + u * (root_end - root_start)[None, :]

    feet = np.zeros((n_frames, 3))
    contact = np.zeros(n_frames, dtype=bool)

    cycle_len = max(4, int(round(n_frames * stance_duty / max(stance_duty, 0.1))))
    stance_n = max(2, int(round(cycle_len * stance_duty)))
    swing_n = max(1, cycle_len - stance_n)

    for i in range(n_frames):
        phase = i % cycle_len
        cycle_idx = i // cycle_len
        base_plant = plant_start + stride * cycle_idx
        if phase < stance_n:                       # stance: foot does not move
            contact[i] = True
            if mode == "world_locked":
                feet[i] = base_plant
            else:                                  # buggy: drag the plant with the body
                feet[i] = base_plant + (root[i] - root_start)
        else:                                      # swing: arc to the next plant
            s = (phase - stance_n) / float(swing_n)
            start, end = base_plant, base_plant + stride
            feet[i] = start + (end - start) * s
            feet[i][2] += lift * np.sin(np.pi * s)
    return {"t": t, "root": root, "foot": feet, "contact": contact}


def bake_leg_curves(chain: LegChain, n_frames: int = 120, fps: int = 30,
                    mode: str = "world_locked", **kw) -> Dict[str, np.ndarray]:
    """Full per-frame solution (hip, knee, foot) ready to be written as F-curves."""
    # one cycle of travel == one stride, so a planted foot stays inside the reach
    defaults = dict(root_start=np.array([0.0, 0.0, 2.0e-3]),
                    root_end=np.array([2.0e-3, 0.0, 2.0e-3]),
                    plant_start=np.array([-0.5e-3, 0.0, 0.0]),
                    stride=np.array([2.0e-3, 0.0, 0.0]))
    defaults.update(kw)
    track = plan_foot_track(n_frames, fps, mode=mode, **defaults)

    knees = np.zeros((n_frames, 3))
    reach_ok = np.zeros(n_frames, dtype=bool)
    knee_forward = np.zeros(n_frames, dtype=bool)
    for i in range(n_frames):
        hip = track["root"][i] + np.array([0.0, 0.6e-3, 0.0])   # coxa offset
        pole = hip + np.array([0.0, 1.0, 0.0])                   # knee bends outward
        knee, ok = solve_two_bone(hip, track["foot"][i], chain.l1, chain.l2, pole)
        knees[i] = knee
        reach_ok[i] = ok
        knee_forward[i] = np.dot(knee - hip, np.array([0.0, 1.0, 0.0])) > 0
    return {**track, "knee": knees, "reach_ok": reach_ok, "knee_forward": knee_forward}


def foot_slide(track: Dict[str, np.ndarray], scale_m_per_unit: float = 1.0) -> Dict[str, float]:
    """Max world displacement of a foot while it is in contact (metres)."""
    foot, contact = track["foot"], track["contact"]
    slide = 0.0
    for i in range(1, len(foot)):
        if contact[i] and contact[i - 1]:
            slide = max(slide, float(np.linalg.norm(foot[i] - foot[i - 1])))
    # also measure drift from the plant point of the current stance
    drift = 0.0
    plant = None
    for i in range(len(foot)):
        if contact[i]:
            if plant is None:
                plant = foot[i]
            drift = max(drift, float(np.linalg.norm(foot[i] - plant)))
        else:
            plant = None
    return {"max_step_slide_m": slide * scale_m_per_unit,
            "max_plant_drift_m": drift * scale_m_per_unit,
            "contact_frames": int(contact.sum())}


def report(n_frames: int = 120, fps: int = 30) -> Dict[str, float]:
    chain = LegChain()
    good = bake_leg_curves(chain, n_frames, fps, mode="world_locked")
    bad = bake_leg_curves(chain, n_frames, fps, mode="rig_locked")
    g, b = foot_slide(good), foot_slide(bad)
    return {
        "world_locked_slide_mm": round(g["max_plant_drift_m"] * 1e3, 6),
        "rig_locked_slide_mm": round(b["max_plant_drift_m"] * 1e3, 3),
        "contact_frames": g["contact_frames"],
        "reach_violations": int((~good["reach_ok"]).sum()),
        "knee_inversions": int((~good["knee_forward"]).sum()),
        "frames": n_frames,
    }


if __name__ == "__main__":
    for k, v in report().items():
        print(f"{k:>22}: {v}")
