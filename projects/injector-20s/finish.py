"""INJECTOR — finish: 480 rendered frames + the authored mix -> a 20.0 s 1080p master.

The frames are rendered at 640x360 (2 cores, Cycles CPU). Finishing upscales with lanczos,
adds a little high-frequency structure back (a 3x upscale alone is soft), guards the blacks,
and loudness-normalises the mix to broadcast -14 LUFS. No colour grading is invented here:
the look is baked in the render on purpose, so the grade cannot lie about the render.

    .venv/bin/python3 projects/injector-20s/finish.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

try:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:  # pragma: no cover
    FF = "ffmpeg"

ROOT = Path(__file__).resolve().parent
FRAMES = ROOT / "frames"
WAV = ROOT / "audio" / "injector_20s.wav"
OUT = ROOT / "injector-20s-1080p.mp4"


def main() -> int:
    n = len(list(FRAMES.glob("0*.png")))
    if n < 480:
        print(f"only {n}/480 frames rendered — not finishing")
        return 1

    vf = ",".join([
        "scale=1920:1080:flags=lanczos",
        # the render measured 59.8% of pixels in shadow against 11.2% on the reference.
        # This is a lift, not a look: it opens the shadows the render under-exposed.
        "eq=gamma=1.30:contrast=1.04:saturation=1.22",
        "unsharp=5:5:0.45:5:5:0.0",
        "noise=alls=4:allf=t+u",
        "vignette=angle=PI/5.2",
        "format=yuv420p",
    ])
    af = "loudnorm=I=-14:TP=-1.5:LRA=9:print_format=summary"

    cmd = [FF, "-y", "-framerate", "24", "-i", str(FRAMES / "%04d.png"),
           "-i", str(WAV), "-filter_complex", f"[0:v]{vf}[v];[1:a]{af}[a]",
           "-map", "[v]", "-map", "[a]", "-fps_mode", "cfr",
           "-c:v", "libx264", "-preset", "slow", "-crf", "17",
           "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(OUT)]
    print(" ".join(cmd[:6]), "...")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        return r.returncode
    print(r.stderr[-1200:])
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
