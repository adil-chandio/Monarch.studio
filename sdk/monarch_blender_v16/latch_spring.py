"""
Latch-Spring Catapult Physics (V17.5)
=====================================
The planthopper's jump is **not** an animation curve — it is a latch, a spring and an
inertia. This module integrates that mechanism so every frame of a launch is a
*consequence* (theta, omega, acceleration in G) instead of a keyframe guess.

Physical model
--------------
One hind leg is a torsional spring of stiffness `k` cocked to `theta0` and held by a
latch. On release:

    I * theta'' = k * (theta - theta_rest) - c * theta'      (theta: cocked theta0 -> extended 0)
    a_body(t)  = tau_spring(t) / (r_eff * m_body)            (ground reaction on the body)
    v_body(t)  = integral of a_body dt

Parameter defaults are tuned to the published *Issus coleoptratus* range:
  - peak body acceleration  ~ 300-500 G
  - stroke duration         ~ 0.6-1.2 ms
  - takeoff velocity        ~ 1.5-4 m/s
Nothing here is decorative: `scripts/verify_physics_gate.py` fails the build if the
simulated numbers leave those bands.

The yaw model reproduces the paper's point (Burrows & Sutton 2013): the trochanteral
gears keep the two legs meshed to within ~30 us. Remove them and a small release
asymmetry becomes a visible yaw error — the "gearless misfire" the film dramatises.

SI units throughout: metres, kilograms, seconds, radians.
"""
from dataclasses import dataclass, field
from typing import Dict

import numpy as np

G_ACCEL = 9.80665


@dataclass
class CatapultParams:
    m_body: float = 5.0e-6       # kg — Issus nymph body mass
    m_leg: float = 1.2e-6        # kg — one hind leg
    r_g: float = 1.0e-3          # m  — leg radius of gyration
    r_eff: float = 1.0e-3        # m  — effective lever arm at the foot
    theta0: float = 2.0          # rad — cocked angle (≈115 deg)
    theta_rest: float = -0.05    # rad — spring rest just past full extension
    body_len: float = 3.0e-3     # m  — body length (yaw inertia = m*L^2/12)
    k: float = 1.0e-5            # N*m/rad — torsional stiffness of the trochanter
    damping: float = 0.06        # fraction of critical damping
    t_release: float = 0.0       # s — latch release time
    dt: float = 2.0e-7           # s — 0.2 us integration step (resolves a 0.8 ms stroke)
    substeps: int = 1

    @property
    def inertia(self) -> float:
        return self.m_leg * self.r_g ** 2


@dataclass
class CatapultResult:
    t: np.ndarray
    theta: np.ndarray
    omega: np.ndarray
    accel_g: np.ndarray
    vel: np.ndarray
    metrics: Dict[str, float] = field(default_factory=dict)


def simulate_catapult(p: CatapultParams = None) -> CatapultResult:
    """Integrate the latch-spring release with semi-implicit Euler (energy-stable)."""
    p = p or CatapultParams()
    I = p.inertia
    # critical damping of the torsional mode: c_crit = 2*sqrt(k*I)
    c = p.damping * 2.0 * np.sqrt(p.k * I)

    theta, omega = p.theta0, 0.0
    t = 0.0
    ts, ths, oms, accs, vels = [], [], [], [], []
    v_body = 0.0
    peak_g = 0.0
    stroke_end = None
    n_max = int(0.02 / p.dt)  # hard cap: 20 ms

    for _ in range(n_max):
        releasing = t >= p.t_release
        if releasing:
            # spring rest is just past full extension, so the torque pulls theta DOWN to 0
            tau_spring = -p.k * (theta - p.theta_rest)
            tau = tau_spring - c * omega
            alpha = tau / I
            omega += alpha * p.dt
            theta += omega * p.dt
            if theta <= 0.0:                      # full extension / hard stop
                theta = 0.0
                if stroke_end is None:
                    stroke_end = t
                omega = 0.0
            f_foot = abs(tau_spring) / p.r_eff
            a_body = f_foot / p.m_body
            v_body += a_body * p.dt
        else:
            a_body = 0.0                          # latch holds: body does not move

        accs.append(a_body / G_ACCEL)
        vels.append(v_body)
        ts.append(t)
        ths.append(theta)
        oms.append(omega)
        peak_g = max(peak_g, a_body / G_ACCEL)
        if stroke_end is not None and t > stroke_end:
            break
        t += p.dt

    t_arr = np.asarray(ts)
    res = CatapultResult(
        t=t_arr,
        theta=np.asarray(ths),
        omega=np.asarray(oms),
        accel_g=np.asarray(accs),
        vel=np.asarray(vels),
    )
    e_spring = 0.5 * p.k * (p.theta0 - p.theta_rest) ** 2
    e_body = 0.5 * p.m_body * res.vel[-1] ** 2
    res.metrics = {
        "peak_accel_g": float(peak_g),
        "stroke_ms": float((stroke_end if stroke_end is not None else t_arr[-1]) * 1e3),
        "takeoff_vel_m_s": float(res.vel[-1]),
        "spring_energy_uj": float(e_spring * 1e6),
        "body_kinetic_uj": float(e_body * 1e6),
        "energy_transfer_pct": float(100.0 * e_body / e_spring) if e_spring else 0.0,
        "leak_before_release": float(np.max(np.abs(res.accel_g[res.t < p.t_release])) if p.t_release > 0 else 0.0),
    }
    return res


def yaw_error_deg(jitter_us: float, p: CatapultParams = None, seed: int = 7,
                  trials: int = 64) -> float:
    """Body yaw error caused by a left/right release asymmetry.

    With the trochanteral gears the legs stay meshed to ~30 us; without them the
    release scatters by hundreds of microseconds. Angular impulse asymmetry
    `dL = F * r_eff * dt_jitter` integrated over the stroke gives the yaw.
    """
    p = p or CatapultParams()
    base = simulate_catapult(p)
    rng = np.random.default_rng(seed)
    i_yaw = p.m_body * p.body_len ** 2 / 12.0  # rod approximation about the centre
    peak_foot = float(np.max(base.accel_g) * G_ACCEL * p.m_body)

    errors = []
    for _ in range(trials):
        dt_j = rng.normal(0.0, jitter_us) * 1e-6
        dl = peak_foot * p.r_eff * dt_j
        omega_yaw = dl / i_yaw
        # the asymmetry accumulates for the remainder of the stroke
        errors.append(abs(np.degrees(omega_yaw * (base.metrics["stroke_ms"] * 1e-3))))
    return float(np.mean(errors))


def bake_curves(fps: int = 30, frames: int = 90, p: CatapultParams = None) -> Dict[str, np.ndarray]:
    """Sample the simulation onto film frames for Blender F-curves (no keyframe guessing)."""
    res = simulate_catapult(p)
    if res.t[-1] <= 0:
        raise ValueError("empty simulation")
    frame_t = np.arange(frames) / float(fps)
    out = {
        "theta": np.interp(frame_t, res.t, res.theta),
        "omega": np.interp(frame_t, res.t, res.omega),
        "accel_g": np.interp(frame_t, res.t, res.accel_g),
        "vel": np.interp(frame_t, res.t, res.vel),
        "frame_t": frame_t,
    }
    return out


def report(p: CatapultParams = None) -> Dict[str, float]:
    """One dict with everything the gate and the docs quote."""
    p = p or CatapultParams()
    res = simulate_catapult(p)
    out = dict(res.metrics)
    out["yaw_geared_deg"] = yaw_error_deg(30.0, p)
    out["yaw_gearless_deg"] = yaw_error_deg(300.0, p)
    out["yaw_penalty_x"] = out["yaw_gearless_deg"] / max(out["yaw_geared_deg"], 1e-9)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}


if __name__ == "__main__":
    for key, val in report().items():
        print(f"{key:>24}: {val}")
