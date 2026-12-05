#!/usr/bin/env bash
# ==============================================================================
# Monarch Studio V16 — 1-Command Headless Blender 4.5 LTS Cycles Bootstrapper
# ==============================================================================
# Run this FIRST in every new chat session before building or rendering any video:
#   bash scripts/bootstrap_v16_blender.sh
#
# What it sets up idempotently (~45s cold, ~2s warm):
#   1. Python 3.11 `.venv` with `bpy==4.5.17`, `trimesh`, `scikit-image`, `scipy`,
#      `pillow`, `imageio-ffmpeg`, `numpy==1.26.4`
#   2. Headless X11/GLX/XKB/SM/ICE shared library shims in `/tmp/bpy_shims`
#   3. CC0 32-bit `.hdr` IBL maps & PBR textures in `/tmp/v16_assets` via
#      `api.github.com` (`Accept: application/vnd.github.raw` — avoids raw TLS EOF)
#   4. Live Blender 4.5 `CYCLES` + `OPENIMAGEDENOISE` smoke render verification
# ==============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SHIM_DIR="/tmp/bpy_shims"
ASSET_DIR="/tmp/v16_assets"
VENV_DIR="${REPO_ROOT}/.venv"

echo "[1/4] Compiling headless X11/GLX shared library shims -> ${SHIM_DIR}"
mkdir -p "${SHIM_DIR}"
for lib in libXrender.so.1 libXfixes.so.3 libXi.so.6 libxkbcommon.so.0 libSM.so.6 libICE.so.6 libGL.so.1; do
  if [ ! -f "${SHIM_DIR}/${lib}" ]; then
    gcc -shared -fPIC -O2 -Wl,-soname,"${lib}" \
      "${REPO_ROOT}/scripts/c_shims/headless_shims.c" \
      -o "${SHIM_DIR}/${lib}"
  fi
done

echo "[2/4] Ensuring Python virtualenv & Blender 4.5.17 stack -> ${VENV_DIR}"
if [ ! -x "${VENV_DIR}/bin/python3" ]; then
  python3 -m venv "${VENV_DIR}"
fi

if ! LD_LIBRARY_PATH="${SHIM_DIR}" "${VENV_DIR}/bin/python3" -c "import bpy, trimesh, skimage, PIL, imageio_ffmpeg, soundfile, pedalboard, pyloudnorm" >/dev/null 2>&1; then
  "${VENV_DIR}/bin/pip" install --upgrade pip -q
  "${VENV_DIR}/bin/pip" install -r "${REPO_ROOT}/requirements-v16.txt"
fi

echo "[3/4] Caching CC0 HDRI lighting maps & PBR textures -> ${ASSET_DIR}"
mkdir -p "${ASSET_DIR}/hdr" "${ASSET_DIR}/tex" "${ASSET_DIR}/glb"

fetch_gh_raw() {
  local owner_repo="$1"
  local repo_path="$2"
  local dest="$3"
  if [ -s "${dest}" ]; then
    return 0
  fi
  echo "  Downloading ${repo_path} -> ${dest}"
  curl -fsSL \
    -H "Accept: application/vnd.github.raw" \
    -H "User-Agent: MonarchStudio-V16-Bootstrap" \
    "https://api.github.com/repos/${owner_repo}/contents/${repo_path}" \
    -o "${dest}"
}

# Studio & Outdoor 32-bit Radiance HDRIs (CC0 via mrdoob/three.js)
fetch_gh_raw "mrdoob/three.js" "examples/textures/equirectangular/spruit_sunrise_1k.hdr" "${ASSET_DIR}/hdr/spruit_sunrise_1k.hdr"
fetch_gh_raw "mrdoob/three.js" "examples/textures/equirectangular/ferndale_studio_04_1k.hdr" "${ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr"
fetch_gh_raw "mrdoob/three.js" "examples/textures/equirectangular/quarry_01_1k.hdr" "${ASSET_DIR}/hdr/quarry_01_1k.hdr"

# Photographed Architectural & Surface PBR Maps
fetch_gh_raw "mrdoob/three.js" "examples/textures/brick_diffuse.jpg" "${ASSET_DIR}/tex/brick_diffuse.jpg"
fetch_gh_raw "mrdoob/three.js" "examples/textures/brick_bump.jpg" "${ASSET_DIR}/tex/brick_bump.jpg"
fetch_gh_raw "mrdoob/three.js" "examples/textures/brick_roughness.jpg" "${ASSET_DIR}/tex/brick_roughness.jpg"
fetch_gh_raw "mrdoob/three.js" "examples/textures/hardwood2_diffuse.jpg" "${ASSET_DIR}/tex/hardwood2_diffuse.jpg"
fetch_gh_raw "mrdoob/three.js" "examples/textures/hardwood2_bump.jpg" "${ASSET_DIR}/tex/hardwood2_bump.jpg"
fetch_gh_raw "mrdoob/three.js" "examples/textures/hardwood2_roughness.jpg" "${ASSET_DIR}/tex/hardwood2_roughness.jpg"
fetch_gh_raw "mrdoob/three.js" "examples/textures/waternormals.jpg" "${ASSET_DIR}/tex/waternormals.jpg"

echo "[4/4] Running Headless Blender 4.5 CYCLES + OpenImageDenoise smoke test..."
LD_LIBRARY_PATH="${SHIM_DIR}" "${VENV_DIR}/bin/python3" - << 'PYEOF'
import os, bpy, imageio_ffmpeg
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 2
sc.cycles.use_denoising = True
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_prefilter = "NONE"
sc.render.resolution_x = 64
sc.render.resolution_y = 64
bpy.ops.mesh.primitive_ico_sphere_add(radius=1.0, location=(0, 0, 0))
cam_d = bpy.data.cameras.new("SmokeCam")
cam = bpy.data.objects.new("SmokeCam", cam_d)
cam.location = (0, -4, 0)
cam.rotation_euler = (1.5708, 0, 0)
sc.collection.objects.link(cam)
sc.camera = cam
out_png = "/tmp/bpy_shims/smoke_ok.png"
sc.render.filepath = out_png
bpy.ops.render.render(write_still=True)
assert os.path.exists(out_png) and os.path.getsize(out_png) > 200, "Smoke PNG missing!"
ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
print(f"[OK] Blender {bpy.app.version_string} CYCLES + OIDN verified | FFmpeg: {ffmpeg_exe}")
PYEOF
