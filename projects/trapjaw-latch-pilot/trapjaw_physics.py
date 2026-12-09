"""
Trap-jaw latch physics — calibrated to the published strike, then gated
=======================================================================
The mandible is a torsional spring released by a latch, which is exactly what
`sdk/monarch_blender_v16/latch_spring.py` integrates. Only the parameters differ:

    published (Patek et al. 2006, Odontomachus):  strike 0.13 +/- 0.01 ms,
    tip speed 35-64 m/s

Nothing here is tuned to "look fast": `calibrate()` solves the torsional stiffness
from those two numbers, and `check()` fails if the solved model cannot reproduce
them. The solved `k` is then used verbatim by the render for the jaw rotation.

Physical inputs (all measured or derived, never asserted):
  mandible mass     1.8e-7 kg   (0.15 mm^3 cuticle at 1.2 g/cm^3)
  radius of gyration 0.8e-3 m   (a jaw is a wedge, not a rod)
  lever arm          1.5e-3 m   (socket to tip)
  stroke             pi rad     (180 deg, the trap-jaw's cocked angle)
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from sdk.monarch_blender_v16.latch_spring import CatapultParams, simulate_catapult  # noqa: E402

STRIKE_MS = 0.13            # Patek et al. 2006
STRIKE_MS_TOL = 0.02
TIP_SPEED_MIN, TIP_SPEED_MAX = 35.0, 64.0   # m/s, published range
TIP_G_MIN, TIP_G_MAX = 3.0e4, 3.0e5         # "on the order of 10^5 g", published

BASE = CatapultParams(
    m_body=1.2e-5,          # whole ant, 12 mg (Odontomachus worker)
    m_leg=1.8e-7,           # one mandible, 0.18 mg
    r_g=0.8e-3,             # radius of gyration of the mandible
    r_eff=1.5e-3,           # socket -> tip
    theta0=np.pi,           # 180 deg cocked
    theta_rest=0.0,
    body_len=12.0e-3,
    k=1.68e-5,              # solved by calibrate()
    damping=0.02,           # cuticle is not a dashpot; near-undamped
    t_release=0.0,
    dt=2.0e-7,              # 0.2 us: resolves a 130 us stroke in 650 steps
)


def metrics(p: CatapultParams) -> dict:
    r = simulate_catapult(p)
    tip_speed = float(abs(r.omega).max() * p.r_eff)
    # Angular acceleration ONLY while the jaw is still travelling. The first version of
    # this metric differentiated the whole curve, and the hard stop (omega -> 0 in one
    # step) injected a fake 9.3e10 rad/s^2 spike. A discontinuous stop has no finite
    # acceleration, so it is excluded rather than reported.
    moving = np.abs(r.omega) > 1e-9
    if moving.sum() > 2:
        t_mv, w_mv = r.t[moving], r.omega[moving]
        alpha = float(np.max(np.abs(np.gradient(w_mv, t_mv))))
    else:
        alpha = 0.0
    # tip acceleration: tangential (alpha*r) + centripetal (omega^2*r)
    tip_accel = float(np.max(np.abs(alpha) * p.r_eff
                             + np.abs(r.omega) ** 2 * p.r_eff))
    tip_accel_g = tip_accel / 9.80665
    return {
        "stroke_ms": r.metrics["stroke_ms"],
        "tip_speed_m_s": tip_speed,
        "peak_omega_rad_s": float(abs(r.omega).max()),
        "peak_accel_g": r.metrics["peak_accel_g"],
        "mandible_angular_accel_rad_s2": alpha,
        "tip_accel_g": tip_accel_g,
        "spring_energy_uj": r.metrics["spring_energy_uj"],
        "energy_log10_j": float(np.log10(max(r.metrics["spring_energy_uj"] * 1e-6, 1e-12))),
        "energy_transfer_pct": r.metrics["energy_transfer_pct"],
        "k_nm_per_rad": p.k,
        "result": r,
    }


def calibrate(target_ms: float = STRIKE_MS, p: CatapultParams = BASE) -> tuple:
    """Solve k so the stroke lands on the published duration. Bisection, not vibes."""
    I = p.inertia
    lo, hi = 1e-7, 1e-1
    for _ in range(80):
        mid = (lo * hi) ** 0.5
        m = metrics(replace(p, k=mid))
        if m["stroke_ms"] > target_ms:
            lo = mid          # too soft -> longer stroke -> raise k
        else:
            hi = mid
    k = (lo * hi) ** 0.5
    return replace(p, k=k), metrics(replace(p, k=k))


def check(m: dict) -> tuple:
    ok = True
    msgs = []
    if abs(m["stroke_ms"] - STRIKE_MS) > STRIKE_MS_TOL:
        ok = False
        msgs.append(f"stroke {m['stroke_ms']:.3f} ms outside {STRIKE_MS}+-{STRIKE_MS_TOL}")
    if not (TIP_SPEED_MIN <= m["tip_speed_m_s"] <= TIP_SPEED_MAX):
        ok = False
        msgs.append(f"tip speed {m['tip_speed_m_s']:.1f} m/s outside "
                    f"{TIP_SPEED_MIN}-{TIP_SPEED_MAX} m/s (published)")
    if not (TIP_G_MIN <= m["tip_accel_g"] <= TIP_G_MAX):
        ok = False
        msgs.append(f"tip acceleration {m['tip_accel_g']:.0f} g outside "
                    f"{TIP_G_MIN:.0e}-{TIP_G_MAX:.0e} g")
    return ok, msgs


def jaw_curve(n_frames: int, fps: int = 30, slow_motion: float = 2400.0) -> np.ndarray:
    """Mandible angle per frame for a bullet-time shot.

    `slow_motion` is how much the strike is stretched: at 2400x a 0.13 ms strike
    occupies 0.31 s of screen time (about 9 frames at 30 fps).
    """
    p, m = calibrate()
    r = m["result"]
    t_screen = np.arange(n_frames) / fps                 # seconds of screen time
    t_real = t_screen / slow_motion                      # seconds of real time
    theta = np.interp(t_real, r.t, r.theta, left=p.theta0, right=0.0)
    return theta


def report() -> dict:
    p, m = calibrate()
    m = dict(m)
    m.pop("result", None)
    print(f"trap-jaw latch, calibrated: k = {p.k:.3e} N*m/rad")
    for key in ("stroke_ms", "tip_speed_m_s", "peak_omega_rad_s",
                "mandible_angular_accel_rad_s2", "tip_accel_g", "spring_energy_uj",
                "energy_log10_j"):
        print(f"  {key:<32} {m[key]:.4g}")
    ok = True
    if abs(m["stroke_ms"] - STRIKE_MS) > STRIKE_MS_TOL:
        ok = False
        print(f"  FAIL stroke {m['stroke_ms']:.3f} ms vs {STRIKE_MS} ms")
    if not (TIP_SPEED_MIN <= m["tip_speed_m_s"] <= TIP_SPEED_MAX):
        ok = False
        print(f"  FAIL tip speed {m['tip_speed_m_s']:.1f} m/s outside published range")
    if not (TIP_G_MIN <= m["tip_accel_g"] <= TIP_G_MAX):
        ok = False
        print(f"  FAIL tip accel {m['tip_accel_g']:.0f} g outside 3e4-3e5 g")
    print(f"GATE {'PASSED' if ok else 'FAILED'} — the model reproduces the measured strike")
    return {"ok": ok, "params": p, "metrics": m}


if __name__ == "__main__":
    sys.exit(0 if report()["ok"] else 1)
