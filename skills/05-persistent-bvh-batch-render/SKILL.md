---
name: 05-persistent-bvh-batch-render
description: Execute crash-safe, idempotent persistent-BVH Blender Cycles frame batches within 2-vCPU / 3.8 GiB RAM sandbox budgets. Use when a frame batch must survive a crash inside a 2-vCPU sandbox.
metadata:
  status: prose-only
---

# Skill 05 — Persistent-BVH Batch Rendering (`540x960 @ 3-4 spp` + OIDN)

## Hardware Profile & Resolution Strategy
- Typical sandbox compute: `2x Xeon vCPUs (AVX-512)`, `3.8 GiB RAM` (`0B` swap).
- **Optimal Cinema Pipeline:**
  1. Path-trace 3D plates at **`540x960`** (`9:16`) or **`960x540`** (`16:9`) at **`3–4 samples` + `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`, `prefilter='NONE'`)** with `scene.render.use_persistent_data = True` (`~6.5–8.5s/frame`, `< 650 MiB` peak RAM).
  2. Upscale 3D plates `2x` via Lanczos + Contrast-Adaptive Unsharp (`CAS`) + subtle 35mm grain to **`1080x1920`**, then composite **native `1080x1920` vector HUD & typography** on top (Skill 06).

## Crash-Safe Batch Execution Rules
1. **Store Raw PNG Sequences in `/tmp/`:**
   - Write raw Cycles frames to `/tmp/<project>_build/frames_3d/frame_%04d.png` so intermediate hundreds of megabytes never bloat the Git workspace snapshot.
2. **One Persistent Scene Per Shot (`--shot S01 --start A --end B`):**
   - Build the Blender scene ONCE at the start of a shot and loop `f in range(f_start, f_end + 1)` updating only object transforms/camera so textures and static meshes remain cached in memory.
   - Always include idempotent skip at the top of the frame loop:
     ```python
     if os.path.exists(out_path) and os.path.getsize(out_path) > 4096:
         continue
     ```
3. **Single Process Uses Both Cores Automatically:**
   - Cycles + OIDN automatically saturates `~197%` CPU across both Xeon cores; run shots sequentially in `200–250` frame batches (`timeout=1800`).
   - If a `bash` command hits a platform timeout while `bpy` is mid-batch, check `ps aux | grep python3` first before launching a duplicate process! Wait for any active `PID` (`while kill -0 <PID> 2>/dev/null; do sleep 3; done`) and then resume cleanly from the next unrendered frame.
