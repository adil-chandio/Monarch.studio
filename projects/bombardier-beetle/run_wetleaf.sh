#!/usr/bin/env bash
# Wet Leaf: gate -> sound -> compose -> master, in one command.
#
#   bash projects/bombardier-beetle/run_wetleaf.sh /tmp/wetleaf/frames
#
# The order matters. The gate runs on raw plates (it is judging motion, not
# grain); the finish is applied during compose at delivery resolution; the sound
# bed is written from the shot plan so picture and audio can never drift apart.
set -euo pipefail

FRAMES="${1:-/tmp/wetleaf_frames}"
OUT="${2:-media_tmp/wet-leaf-90s.mp4}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

echo "== 1/4  craft gate"
.venv/bin/python3 projects/bombardier-beetle/craft/craft_gate.py \
    --frames "$FRAMES" --audio /tmp/wetleaf/mix.wav || echo "   (gate reported failures above)"

echo "== 2/4  sound bed"
.venv/bin/python3 projects/bombardier-beetle/craft/sound_bed.py --out /tmp/wetleaf/mix.wav

echo "== 3/4  compose (finish at 1080p, mux)"
.venv/bin/python3 projects/bombardier-beetle/compose_wetleaf.py \
    --frames "$FRAMES" --audio /tmp/wetleaf/mix.wav --out "$OUT" --crf 18

echo "== 4/4  web transcode (bt709 limited range)"
.venv/bin/python3 - "$OUT" <<'PY'
import subprocess, sys
from pathlib import Path
import imageio_ffmpeg
src = Path(sys.argv[1]); dst = src.with_name(src.stem + "-web.mp4")
ff = imageio_ffmpeg.get_ffmpeg_exe()
subprocess.run([ff, "-y", "-i", str(src),
                "-vf", "scale=in_range=full:out_range=tv,format=yuv420p",
                "-c:v", "libx264", "-preset", "slow", "-crf", "19",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-color_range", "tv", "-profile:v", "high", "-level", "4.1",
                "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(dst)], check=True)
print(f"web -> {dst}  {dst.stat().st_size/1e6:.1f} MB")
PY

ls -la "$OUT"
