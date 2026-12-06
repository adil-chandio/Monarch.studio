"""
Monarch Studio — Render Backend Parity (V18.2 P6)
=================================================
A GPU is only an optimisation if the frame it produces is the *same frame* we
look-developed on the CPU. This module does two separate jobs and refuses to
confuse them:

  1. **Readiness** — can this film even be moved to a GPU without changing the
     picture, and what will change it? (`readiness()`)
  2. **Parity** — did the GPU frame actually match the CPU frame?
     (`parity()`, SSIM + runtime ratio)

The distinction matters because readiness is checkable today, on any machine,
while parity needs a GPU in the room. `verify_gpu_parity.py --probe` reports
`gpu_present: false` honestly instead of implying the GPU path was validated.

Measured CPU baseline in this repository (`benchmarks/PRODUCTION_LEDGER.md`):
`9.1 s/frame` at `4 spp` and `540x960`.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[2]

# Preference order: OptiX > CUDA > HIP > oneAPI > Metal > CPU. The first entry the
# build actually exposes with a GPU device wins; CPU is the floor, never a fallback
# we pretend not to need.
DEVICE_ORDER = ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL", "CPU")

# Parity bar for "same picture": OIDN/GPU micro-variance is allowed, a different
# exposure/lens is not. Matches the visual gate's philosophy, tighter number.
PARITY_SSIM_MIN = 0.985
SPEEDUP_REQUIRED = 5.0
PARITY_MEAN_DELTA_MAX = 0.010     # average luminance shift between devices
PARITY_P99_DELTA_MAX = 0.060      # worst-case tonal shift (highlights/clipping)

# Below this sample count, device-level sampling differences start to show up in
# the denoised result; parity must be measured, not assumed.
LOW_SPP_RISK = 8


def _visual_gate():
    spec = importlib.util.spec_from_file_location(
        "monarch_verify_visual_gate", REPO / "scripts" / "verify_visual_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# --------------------------------------------------------------------- probing
def probe(bpy_module=None) -> Dict[str, Any]:
    """What devices can this Blender build actually see? Never guesses."""
    if bpy_module is None:
        try:
            import bpy as bpy_module  # type: ignore
        except Exception as exc:  # pragma: no cover - environment dependent
            return {"bpy": None, "available": False, "gpu_present": False,
                    "best": "CPU", "devices": {}, "error": f"{type(exc).__name__}: {exc}"}

    prefs = bpy_module.context.preferences.addons["cycles"].preferences
    devices: Dict[str, List[str]] = {}
    for dtype in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = dtype
            prefs.get_devices()
            names = [d.name for d in prefs.devices if d.type == "GPU"]
            devices[dtype] = names
        except Exception:
            devices[dtype] = []
    best = next((d for d in DEVICE_ORDER if devices.get(d)), "CPU")
    gpu_present = best != "CPU"
    return {"bpy": bpy_module.app.version_string, "available": True,
            "gpu_present": gpu_present, "best": best, "devices": devices,
            "cpu": next((d.name for d in prefs.devices if d.type == "CPU"), "unknown")}


# ------------------------------------------------------------------ configuring
def configure(scene, device: str = "AUTO", seed: int = 11, probe_result=None) -> Dict[str, Any]:
    """Apply a backend to a Cycles scene, returning exactly what was set.

    Determinism rules: fixed seed, adaptive sampling off by default (it is the
    single biggest source of CPU/GPU divergence), persistent data on.
    """
    p = probe_result or probe()
    chosen = p["best"] if device == "AUTO" else device
    cy = scene.cycles
    cy.device = "CPU" if chosen == "CPU" else "GPU"
    cy.seed = seed
    cy.use_animated_seed = False
    cy.use_adaptive_sampling = False
    cy.use_denoising = True
    cy.use_persistent_data = True
    if chosen != "CPU":
        prefs = __import__("bpy").context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = chosen
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == "GPU"
    return {"device_type": chosen, "cycles_device": cy.device, "seed": seed,
            "adaptive_sampling": False, "persistent_data": True,
            "denoiser": getattr(cy, "denoiser", None)}


# ------------------------------------------------------------------- readiness
def readiness(film: dict) -> Dict[str, Any]:
    """Blockers (will change the picture) vs warnings (may change it, measure first)."""
    blockers: List[str] = []
    warnings: List[str] = []
    r = film.get("render") or {}
    shots = (film.get("shots") or {}).values()

    if not shots:
        blockers.append("film declares no shots — nothing to render")
    spps = sorted({int(s.get("spp", 0)) for s in shots}) if shots else []
    if spps and min(spps) < LOW_SPP_RISK:
        warnings.append(f"spp {spps} is below {LOW_SPP_RISK}; device sampling noise is "
                        f"visible after denoise — run parity before trusting a GPU frame")
    if r.get("denoiser") and r["denoiser"] != "OPENIMAGEDENOISE":
        blockers.append(f"denoiser '{r['denoiser']}' differs by device (OptiX vs OIDN "
                        f"produce different pixels); pin OPENIMAGEDENOISE on both")
    if r.get("motion_blur") and r.get("denoising_passes") != "RGB_ALBEDO":
        warnings.append("motion blur with denoising passes other than RGB_ALBEDO stipples "
                        "fast edges — fix before comparing devices")
    if "seed" not in (film.get("render") or {}) and "seed" not in film:
        warnings.append("no fixed seed in film.json — `configure()` pins seed=11; "
                        "unpinned seeds make any parity number meaningless")
    if r.get("engine", "CYCLES") != "CYCLES":
        blockers.append(f"engine '{r.get('engine')}' has no GPU parity story here")
    if (film.get("render") or {}).get("resolution") and max(r["resolution"]) > 2048:
        warnings.append("resolution above 2048px: VRAM must be measured, not assumed")

    return {"film": film.get("id"), "gpu_ready": not blockers,
            "blockers": blockers, "warnings": warnings,
            "spp": spps, "resolution": r.get("resolution")}


# ---------------------------------------------------------------------- parity
def _luma(path):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(path).convert("L"), dtype=np.float64) / 255.0


def tone_delta(ref_png, cand_png) -> Dict[str, float]:
    """Exposure/tone agreement, which SSIM alone under-reports on low-contrast frames."""
    import numpy as np
    a, b = _luma(ref_png), _luma(cand_png)
    if a.shape != b.shape:
        from PIL import Image
        b = np.asarray(Image.open(cand_png).convert("L").resize(
            (a.shape[1], a.shape[0])), dtype=np.float64) / 255.0
    d = np.abs(a - b)
    return {"mean_delta": round(float(d.mean()), 5),
            "p99_delta": round(float(np.percentile(d, 99)), 5)}


def parity(ref_png, cand_png, cpu_seconds: float | None = None,
           gpu_seconds: float | None = None) -> Dict[str, Any]:
    """SSIM + tone + speed. All must hold: a fast wrong frame is not an optimisation.

    Why tone as well as SSIM: SSIM is structurally forgiving on dark macro frames and
    on pure sampling noise. A re-seeded frame legitimately scores ~0.996 — so SSIM
    alone would also forgive a device that integrates light slightly differently.
    The tone bars catch that; the SSIM bar catches geometry/lens/shading breakage.
    """
    vg = _visual_gate()
    cmp = vg.compare(ref_png, cand_png, threshold=PARITY_SSIM_MIN)
    tone = tone_delta(ref_png, cand_png)
    tone_ok = (tone["mean_delta"] <= PARITY_MEAN_DELTA_MAX
               and tone["p99_delta"] <= PARITY_P99_DELTA_MAX)
    out = {"reference": str(ref_png), "candidate": str(cand_png),
           "ssim": cmp["ssim"], "mae": cmp["mae"], "ssim_passed": cmp["passed"],
           **tone, "tone_passed": tone_ok}
    if cpu_seconds and gpu_seconds:
        speed = cpu_seconds / max(float(gpu_seconds), 1e-6)
        out.update({"cpu_s": cpu_seconds, "gpu_s": gpu_seconds,
                    "speedup": round(speed, 2), "speedup_passed": speed >= SPEEDUP_REQUIRED})
    out["passed"] = (out["ssim_passed"] and out["tone_passed"]
                     and out.get("speedup_passed", True))
    return out


def summarise(report: Dict[str, Any]) -> str:
    lines = [f"gpu readiness for '{report['film']}': "
             f"{'READY' if report['gpu_ready'] else 'BLOCKED'}"]
    for b in report["blockers"]:
        lines.append(f"  BLOCKER {b}")
    for w in report["warnings"]:
        lines.append(f"  warn    {w}")
    if not report["blockers"] and not report["warnings"]:
        lines.append("  no blockers, no warnings")
    return "\n".join(lines)
