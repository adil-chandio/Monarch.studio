#!/usr/bin/env bash
# Mux the mastered 640-second lossless audio (FLAC) with the picture-only 1080p render,
# chapter metadata, and a Drive-upload-safe H.264/AAC encode (<100 MB for the Drive limit).
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$PROJECT_DIR/../.." && pwd)"
BUILD_DIR="${MONARCH_EVOLUTION_BUILD:-$PROJECT_DIR/renders/build}"
FFMPEG="${FFMPEG_BIN:-$REPO_ROOT/.venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2}"
PICTURE="$BUILD_DIR/video/MonarchCam_picture_only_1080p.mp4"
AUDIO="${AUDIO_MASTER:-$PROJECT_DIR/production_audio/evolution_master_audio.flac}"
CHAPTERS="$PROJECT_DIR/chapters.ffmeta"
OUT="$PROJECT_DIR/renders/MONARCH_CAM_5_ANIMALS_FINAL_1080P.mp4"

for required in "$FFMPEG" "$PICTURE" "$AUDIO" "$CHAPTERS"; do
  [[ -s "$required" ]] || { echo "Missing required input: $required" >&2; exit 2; }
done
mkdir -p "$(dirname "$OUT")"

encode_target() {
  local bitrate="$1"  # integer kb/s, e.g. 900
  local tag="$2"
  local passlog="$PROJECT_DIR/renders/encode_pass_${tag}"
  local tmp="$OUT.partial.mp4"
  rm -f "$tmp" "${passlog}"*
  echo "[ENCODE] 1080p H.264 two-pass at ${bitrate} video / 192 kb/s AAC"
  "$FFMPEG" -hide_banner -loglevel warning -y -i "$PICTURE" \
    -map 0:v:0 -an -fps_mode cfr -r 24 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
    -c:v libx264 -preset medium -profile:v high -level:v 4.1 \
    -b:v "${bitrate}k" -maxrate "$((bitrate + 200))k" -bufsize "$((bitrate * 2))k" \
    -g 48 -keyint_min 48 -sc_threshold 0 -pass 1 -passlogfile "$passlog" \
    -f null /dev/null
  "$FFMPEG" -hide_banner -loglevel warning -y -i "$PICTURE" -i "$AUDIO" \
    -f ffmetadata -i "$CHAPTERS" \
    -map 0:v:0 -map 1:a:0 -map_metadata 2 -map_chapters 2 \
    -fps_mode cfr -r 24 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
    -c:v libx264 -preset medium -profile:v high -level:v 4.1 \
    -b:v "${bitrate}k" -maxrate "$((bitrate + 200))k" -bufsize "$((bitrate * 2))k" \
    -g 48 -keyint_min 48 -sc_threshold 0 -pass 2 -passlogfile "$passlog" \
    -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest -movflags +faststart "$tmp"
  rm -f "${passlog}"*
  [[ -s "$tmp" ]] || { echo "Final MP4 encode failed." >&2; exit 3; }
  mv "$tmp" "$OUT"
}

encode_target 950 950
size="$(stat -c '%s' "$OUT")"
if (( size > 95000000 )); then
  echo "[WARN] ${size} bytes exceeds the safe Drive-upload ceiling; retrying at 800 kb/s video."
  encode_target 800 800
  size="$(stat -c '%s' "$OUT")"
fi
if (( size > 95000000 )); then
  echo "[ERROR] Final file is ${size} bytes; still too large for the 100 MB Drive connector." >&2
  exit 4
fi

echo "[COMPLETE] $OUT (${size} bytes; target 1920x1080, 24 fps, 640s, H.264/AAC with chapters)"
