#!/usr/bin/env python3
"""
Monarch Studio — GPU Parity Gate (V18.2 P6)
===========================================
Two questions, kept apart on purpose:

  readiness  — CAN this film move to a GPU without changing the picture?  (runs everywhere)
  parity     — DID the GPU frame match the CPU frame?                     (needs a GPU)

  .venv/bin/python3 scripts/verify_gpu_parity.py --probe
  .venv/bin/python3 scripts/verify_gpu_parity.py --film films/planthopper-gears-v17.json
  .venv/bin/python3 scripts/verify_gpu_parity.py --pair cpu.png gpu.png --cpu-s 9.1 --gpu-s 1.4
  .venv/bin/python3 scripts/verify_gpu_parity.py --self-test

Exit 0 = the question asked was answered and passed.
A missing GPU is reported as UNVERIFIED, never as a pass.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

THUMBS = REPO / "media" / "deliverables" / "thumbnails"


def _rb():
    from sdk.monarch_blender_v16 import render_backend
    return render_backend


def self_test():
    """The comparison must separate 'same picture, different device' from 'different picture'."""
    from PIL import Image, ImageFilter

    base_path = sorted(THUMBS.glob("thumb_*.jpg"))[0]
    base = Image.open(base_path).convert("RGB")
    tmp = Path("/tmp") if Path("/tmp").is_dir() else REPO
    same = tmp / "parity_same.png"
    soft = tmp / "parity_soft.png"
    base.save(same)
    base.filter(ImageFilter.GaussianBlur(6)).save(soft)

    rb = _rb()
    errors = []

    identical = rb.parity(base_path, same, cpu_seconds=9.1, gpu_seconds=1.4)
    print(f"  [{'ok' if identical['passed'] else 'FAIL'}] identical frame + 6.5x speed "
          f"-> ssim {identical['ssim']:.4f}, passed={identical['passed']}")
    if not identical["passed"]:
        errors.append("identical frame did not pass")

    blurred = rb.parity(base_path, soft, cpu_seconds=9.1, gpu_seconds=1.4)
    print(f"  [{'ok' if not blurred['passed'] else 'FAIL'}] blurred frame "
          f"-> ssim {blurred['ssim']:.4f}, passed={blurred['passed']} (must be False)")
    if blurred["passed"]:
        errors.append("blurred frame passed — the gate cannot see a wrong picture")

    slow = rb.parity(base_path, same, cpu_seconds=9.1, gpu_seconds=3.0)
    print(f"  [{'ok' if not slow['passed'] else 'FAIL'}] identical frame but only 3.0x "
          f"-> speedup {slow['speedup']}x, passed={slow['passed']} (must be False)")
    if slow["passed"]:
        errors.append("3x speedup passed — the bar is 5x")

    # readiness must bite on a film with no shots / a non-OIDN denoiser
    bad = {"id": "broken", "render": {"denoiser": "OPTIX", "engine": "CYCLES",
                                      "resolution": [540, 960]}, "shots": {}}
    rep = rb.readiness(bad)
    print(f"  [{'ok' if not rep['gpu_ready'] else 'FAIL'}] broken film "
          f"-> blocked ({len(rep['blockers'])} blockers)")
    if rep["gpu_ready"]:
        errors.append("film with no shots and an OptiX denoiser was declared ready")

    ok = not errors
    print(f"SELF-TEST {'PASSED' if ok else 'FAILED:' + str(errors)} — "
          f"same frame passes, wrong frame fails, speed bar bites")
    return 0 if ok else 1


BENCH_SCENE = """
import bpy, math
scene = bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = {spp}
scene.cycles.seed = {seed}
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = True
scene.render.resolution_x = {w}
scene.render.resolution_y = {h}
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = r"{out}"
world = bpy.data.worlds.new("w"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.03, 0.06, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0, 0, 0.2))
ball = bpy.context.object
mat = bpy.data.materials.new("m"); mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.55, 0.12, 1)
bsdf.inputs["Metallic"].default_value = 0.9
bsdf.inputs["Roughness"].default_value = 0.25
ball.data.materials.append(mat)
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -1))
bpy.ops.object.light_add(type="AREA", location=(3, -3, 4))
bpy.context.object.data.energy = 400 * {energy_scale}
bpy.context.object.data.size = 2.5
cam_data = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cam_data)
scene.collection.objects.link(cam); scene.camera = cam
cam.location = (0, -6, 1.4)
cam.rotation_euler = (math.radians(78), 0, 0)
cam_data.lens = 50
bpy.ops.render.render(write_still=True)
"""


def real_check(spp=8, w=320, h=568):
    """Proof of the *harness* on real Cycles+OIDN renders, on CPU only.

    Three renders of one synthetic frame:
      A, A2  same seed, same settings  -> must be pixel-identical (reproducibility)
      B      same seed, light 80%      -> a device that integrates light even 20% off
                                          MUST be caught, or the gate is decoration
    A re-seeded render is *legitimately* different (SSIM ~0.996) and must still pass —
    that is the noise floor the bars are tuned above.
    """
    import os
    import subprocess
    import tempfile

    try:
        import bpy  # noqa: F401
    except Exception as exc:
        print(f"real-check: bpy unavailable ({exc}) — skipped, not passed")
        return 2

    rb = _rb()
    out = {}
    cases = (("a", 11, 1.0), ("a2", 11, 1.0), ("reseeded", 12, 1.0), ("dim", 11, 0.8))
    for tag, seed, energy in cases:
        path = Path(tempfile.gettempdir()) / f"monarch_parity_{tag}.png"
        code = BENCH_SCENE.format(spp=spp, seed=seed, w=w, h=h, out=path,
                                  energy_scale=energy)
        res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                             env={**os.environ})
        if res.returncode != 0 or not path.exists():
            print(f"real-check: render '{tag}' failed (rc={res.returncode}) "
                  f"{(res.stderr or '')[-300:]}")
            return 2
        out[tag] = path

    identical = rb.parity(out["a"], out["a2"])
    reseeded = rb.parity(out["a"], out["reseeded"])
    lit = rb.parity(out["a"], out["dim"])

    rows = [
        ("same seed", identical, True,
         "identical frame must pass"),
        ("re-seeded (noise)", reseeded, True,
         "different sampling stream is legitimate; must NOT fail"),
        ("light at 80%", lit, False,
         "a device integrating light differently must FAIL"),
    ]
    ok = True
    for name, rep, want, why in rows:
        good = rep["passed"] is want
        ok = ok and good
        print(f"  [{'ok' if good else 'FAIL'}] {name:<20} ssim {rep['ssim']:.4f}  "
              f"mean_d {rep['mean_delta']:.5f}  p99_d {rep['p99_delta']:.4f}  "
              f"passed={rep['passed']} — {why}")
    print(f"REAL-CHECK {'PASSED' if ok else 'FAILED'} at {spp} spp, {w}x{h}: the parity bars "
          f"forgive noise and catch a light-integration error")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="GPU parity gate")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--film")
    ap.add_argument("--pair", nargs=2, metavar=("CPU_PNG", "GPU_PNG"))
    ap.add_argument("--cpu-s", type=float)
    ap.add_argument("--gpu-s", type=float)
    ap.add_argument("--real-check", action="store_true",
                    help="render a real Cycles frame 4 ways: identical, re-seeded, dimmed")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rb = _rb()

    if a.self_test:
        return self_test()
    if a.real_check:
        return real_check()

    if a.probe:
        p = rb.probe()
        if a.json:
            print(json.dumps(p, indent=2))
            return 0
        print(f"blender      : {p.get('bpy')}")
        print(f"cpu          : {p.get('cpu')}")
        print(f"gpus         : {[n for v in p.get('devices', {}).values() for n in v] or 'none'}")
        print(f"best backend : {p['best']}")
        if not p["gpu_present"]:
            print("\nUNVERIFIED — no GPU in this environment. The GPU path is NOT proven "
                  "here.\nReadiness checks below are still valid; parity needs a GPU box:\n"
                  "  python scripts/verify_gpu_parity.py --pair cpu.png gpu.png "
                  "--cpu-s <s> --gpu-s <s>")
        return 0

    if a.film:
        film = json.loads(Path(a.film).read_text())
        rep = rb.readiness(film)
        if a.json:
            print(json.dumps(rep, indent=2))
        else:
            print(rb.summarise(rep))
            print(f"\nparity bar: SSIM >= {rb.PARITY_SSIM_MIN}, speed >= {rb.SPEEDUP_REQUIRED}x")
        return 0 if rep["gpu_ready"] else 1

    if a.pair:
        rep = rb.parity(a.pair[0], a.pair[1], cpu_seconds=a.cpu_s, gpu_seconds=a.gpu_s)
        if a.json:
            print(json.dumps(rep, indent=2))
        else:
            print(f"ssim {rep['ssim']} (bar {rb.PARITY_SSIM_MIN}) "
                  f"{'PASS' if rep['ssim_passed'] else 'FAIL'}")
            if "speedup" in rep:
                print(f"speed {rep['speedup']}x (bar {rb.SPEEDUP_REQUIRED}x) "
                      f"{'PASS' if rep['speedup_passed'] else 'FAIL'}")
        return 0 if rep["passed"] else 1

    ap.error("pick one of --self-test / --probe / --film / --pair")


if __name__ == "__main__":
    sys.exit(main())
