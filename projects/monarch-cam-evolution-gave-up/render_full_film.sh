#!/usr/bin/env bash
# Resumable full-picture render for the locked 640-second Monarch Cam film.
# It renders at 960x540 (4 Cycles samples + OIDN) and Lanczos-upscales the final
# H.264 picture-only deliverable to the required 1920x1080, 24 fps dimensions.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$PROJECT_DIR/../.." && pwd)"
BUILD_DIR="${MONARCH_EVOLUTION_BUILD:-$PROJECT_DIR/renders/build}"
RESOLUTION="${MONARCH_RENDER_RESOLUTION:-960x540}"
QUALITY="${MONARCH_RENDER_QUALITY:-production}"
BLENDER_PY="${BLENDER_PYTHON:-$REPO_ROOT/.venv/bin/python3}"
FFMPEG="${FFMPEG_BIN:-$REPO_ROOT/.venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2}"
VIDEO_DIR="$BUILD_DIR/video"
mkdir -p "$BUILD_DIR/frames" "$VIDEO_DIR/segments"

if [[ ! -x "$BLENDER_PY" ]]; then echo "Missing Blender Python: $BLENDER_PY" >&2; exit 2; fi
if [[ ! -x "$FFMPEG" ]]; then echo "Missing bundled FFmpeg: $FFMPEG" >&2; exit 2; fi

scenes=(S0 S1 S2 S3 S4 S5 S6)
expected=(1680 2400 2640 2520 2640 2400 1080)

for idx in "${!scenes[@]}"; do
  sid="${scenes[$idx]}"
  count_expected="${expected[$idx]}"
  frames_dir="$BUILD_DIR/frames/$sid"
  segment="$VIDEO_DIR/segments/${sid}_1920x1080.mp4"
  tmp_segment="$segment.partial.mp4"
  mkdir -p "$frames_dir"

  if [[ -s "$segment" ]]; then
    echo "[SKIP] Existing encoded segment $segment"
    continue
  fi

  echo "[SCENE] Rendering $sid at $RESOLUTION, quality=$QUALITY; expected $count_expected frames"
  LD_LIBRARY_PATH=/tmp/bpy_shims "$BLENDER_PY" "$PROJECT_DIR/render_evolution.py" \
    --mode render --scene "$sid" --quality "$QUALITY" --resolution "$RESOLUTION" --out "$BUILD_DIR"

  count_actual="$(find "$frames_dir" -maxdepth 1 -type f -name 'frame_*.png' | wc -l | tr -d ' ')"
  if [[ "$count_actual" != "$count_expected" ]]; then
    echo "[ERROR] $sid has $count_actual frames; expected $count_expected. Keeping frames for resume." >&2
    exit 3
  fi

  echo "[ENCODE] $sid PNG sequence -> 1080p H.264"
  "$FFMPEG" -hide_banner -loglevel warning -y \
    -framerate 24 -start_number 0 -i "$frames_dir/frame_%05d.png" \
    -vf 'scale=1920:1080:flags=lanczos,setsar=1' -fps_mode cfr -r 24 \
    -c:v libx264 -preset fast -crf 17 -profile:v high -level:v 4.1 \
    -pix_fmt yuv420p -g 48 -keyint_min 48 -sc_threshold 0 \
    -movflags +faststart "$tmp_segment"
  if [[ ! -s "$tmp_segment" ]]; then echo "[ERROR] H.264 segment failed for $sid" >&2; exit 4; fi
  mv "$tmp_segment" "$segment"
  rm -f "$frames_dir"/frame_*.png
  rmdir "$frames_dir" 2>/dev/null || true
  echo "[DONE] $sid segment: $segment"
done

concat_list="$VIDEO_DIR/segments.txt"
: > "$concat_list"
for sid in "${scenes[@]}"; do
  segment="$VIDEO_DIR/segments/${sid}_1920x1080.mp4"
  if [[ ! -s "$segment" ]]; then echo "[ERROR] Missing scene segment: $segment" >&2; exit 5; fi
  printf "file '%s'\n" "$segment" >> "$concat_list"
done

picture="$VIDEO_DIR/MonarchCam_picture_only_1080p.mp4"
"$FFMPEG" -hide_banner -loglevel warning -y -f concat -safe 0 -i "$concat_list" \
  -map 0:v:0 -c:v copy -movflags +faststart "$picture"
if [[ ! -s "$picture" ]]; then echo "[ERROR] Picture concat failed" >&2; exit 6; fi

echo "[COMPLETE] Picture-only 1920x1080 / 24 fps file: $picture"
