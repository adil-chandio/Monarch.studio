#!/usr/bin/env python3
"""Wait for the existing full-picture render, then mux and QA the final MP4.

This is a background hand-off helper; it never starts, stops, or duplicates the Blender render.
It intentionally does not upload/share anything. Google Drive sharing must happen only after
its final QA report is reviewed in this session.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parents[1]
BUILD_DIR = Path(os.environ.get("MONARCH_EVOLUTION_BUILD", PROJECT_DIR / "renders" / "build"))
FFMPEG = Path(os.environ.get(
    "FFMPEG_BIN",
    REPO_ROOT / ".venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2",
))
PICTURE = BUILD_DIR / "video" / "MonarchCam_picture_only_1080p.mp4"
FINAL_MP4 = PROJECT_DIR / "renders" / "MONARCH_CAM_5_ANIMALS_FINAL_1080P.mp4"
EXPECTED_FRAMES = 15_360
EXPECTED_FPS = 24
EXPECTED_WIDTH = 1920
EXPECTED_HEIGHT = 1080
EXPECTED_SECONDS = 640.0
EXPECTED_CHAPTERS = 6


def render_command(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except FileNotFoundError:
        return ""


def wait_for_existing_render(pid: int) -> None:
    last_notice = 0.0
    while True:
        command = render_command(pid)
        if "render_full_film.sh" not in command:
            print(f"[RENDER_EXITED] Existing render shell {pid} is no longer running; checking its outputs.", flush=True)
            return
        now = time.monotonic()
        if now - last_notice >= 1800:
            print(f"[RENDER_RUNNING] Waiting on existing render shell {pid}; no second render will be started.", flush=True)
            last_notice = now
        time.sleep(60)


def count_video_frames(path: Path, label: str) -> int:
    command = [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-i", str(path),
               "-map", "0:v:0", "-an", "-f", "framemd5", "-"]
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    assert proc.stdout is not None
    count = 0
    for line in proc.stdout:
        row = line.strip()
        if row and not row.startswith("#"):
            count += 1
            if count % 2400 == 0:
                print(f"[DECODE_QA] {label}: {count}/{EXPECTED_FRAMES} frames decoded", flush=True)
    assert proc.stderr is not None
    stderr = proc.stderr.read()
    code = proc.wait()
    if code:
        raise RuntimeError(f"FFmpeg frame decode failed for {path} (exit {code}): {stderr[-4000:]}")
    return count


def input_probe(path: Path) -> str:
    probe = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-i", str(path), "-map", "0:v:0", "-frames:v", "1", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    if probe.returncode not in (0, 1):
        raise RuntimeError(f"Unable to read stream metadata for {path}: {probe.stderr[-3000:]}")
    return probe.stderr


def parse_probe(path: Path, expected_chapters: int | None = None) -> dict:
    text = input_probe(path)
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", text)
    duration = None
    if duration_match:
        hours, minutes, seconds = duration_match.groups()
        duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    input_header = text.split("Stream mapping:", 1)[0]
    video_lines = [line for line in input_header.splitlines() if "Video:" in line]
    audio_lines = [line for line in input_header.splitlines() if "Audio:" in line]
    chapter_count = len(re.findall(r"Chapter #0:\d+:", input_header))
    video_line = video_lines[0] if video_lines else ""
    audio_line = audio_lines[0] if audio_lines else ""
    info = {
        "duration_sec": duration,
        "width": EXPECTED_WIDTH if "1920x1080" in video_line else None,
        "height": EXPECTED_HEIGHT if "1920x1080" in video_line else None,
        "fps_24_detected": bool(re.search(r"(?:^|[, ])24(?:\.0+)? fps", video_line)),
        "video_stream": video_line.strip(),
        "audio_stream": audio_line.strip(),
        "chapter_count": chapter_count,
    }
    if expected_chapters is not None and chapter_count != expected_chapters:
        raise RuntimeError(f"Expected {expected_chapters} MP4 chapters; found {chapter_count}. Probe: {text[-4000:]}")
    return info


def load_audio_measurement(path: Path) -> dict:
    module_path = PROJECT_DIR / "build_audio_assets.py"
    spec = importlib.util.spec_from_file_location("monarch_audio_builder_for_qa", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load audio QA helper: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.ffmpeg_loudnorm_pass(FFMPEG, path, None)


def assert_video_info(info: dict, file_path: Path) -> None:
    if info["duration_sec"] is None or abs(info["duration_sec"] - EXPECTED_SECONDS) > 0.05:
        raise RuntimeError(f"Expected {EXPECTED_SECONDS}s duration, got {info['duration_sec']}")
    if info["width"] != EXPECTED_WIDTH or info["height"] != EXPECTED_HEIGHT:
        raise RuntimeError(f"Expected 1920x1080 video stream: {info['video_stream']}")
    if not info["fps_24_detected"]:
        raise RuntimeError(f"Expected 24 fps video stream: {info['video_stream']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-pid", type=int, required=True, help="PID of the existing render_full_film.sh shell")
    args = parser.parse_args()

    print(f"[WATCHING] Existing render PID {args.render_pid}; preserving 4-sample quality and timing locks.", flush=True)
    wait_for_existing_render(args.render_pid)

    if not PICTURE.is_file() or PICTURE.stat().st_size < 1_000_000:
        raise RuntimeError(f"The render process ended but the full picture is missing or unexpectedly small: {PICTURE}")
    segments = sorted((BUILD_DIR / "video" / "segments").glob("*_1920x1080.mp4"))
    if len(segments) != 7 or any(p.stat().st_size == 0 for p in segments):
        raise RuntimeError(f"Expected 7 non-empty scene segments before mux; found {len(segments)}")

    print(f"[PICTURE_READY] {PICTURE} ({PICTURE.stat().st_size} bytes); checking every decoded frame.", flush=True)
    picture_probe = parse_probe(PICTURE)
    assert_video_info(picture_probe, PICTURE)
    picture_frames = count_video_frames(PICTURE, "picture-only")
    if picture_frames != EXPECTED_FRAMES:
        raise RuntimeError(f"Picture has {picture_frames} frames; expected {EXPECTED_FRAMES}")

    print("[MUX] Running the project final-delivery encoder with the durable lossless FLAC master.", flush=True)
    env = os.environ.copy()
    env["AUDIO_MASTER"] = str(PROJECT_DIR / "production_audio" / "evolution_master_audio.flac")
    env["FFMPEG_BIN"] = str(FFMPEG)
    mux = subprocess.run(["bash", str(PROJECT_DIR / "build_final_delivery.sh")], cwd=REPO_ROOT,
                         env=env, capture_output=True, text=True, check=False)
    if mux.stdout:
        print(mux.stdout[-12000:], flush=True)
    if mux.stderr:
        print(mux.stderr[-6000:], file=sys.stderr, flush=True)
    if mux.returncode:
        raise RuntimeError(f"Final MP4 mux failed with exit {mux.returncode}")
    if not FINAL_MP4.is_file() or FINAL_MP4.stat().st_size > 95_000_000:
        raise RuntimeError(f"Final MP4 missing or exceeds the safe size limit: {FINAL_MP4}")

    print("[FINAL_QA] Decoding every final video frame and checking streams, duration and chapters.", flush=True)
    final_probe = parse_probe(FINAL_MP4, EXPECTED_CHAPTERS)
    assert_video_info(final_probe, FINAL_MP4)
    final_frames = count_video_frames(FINAL_MP4, "final MP4")
    if final_frames != EXPECTED_FRAMES:
        raise RuntimeError(f"Final MP4 has {final_frames} video frames; expected {EXPECTED_FRAMES}")
    if "Audio:" not in final_probe["audio_stream"] or "48000 Hz" not in final_probe["audio_stream"] or "stereo" not in final_probe["audio_stream"].lower():
        raise RuntimeError(f"Expected 48 kHz stereo AAC audio: {final_probe['audio_stream']}")

    audio_report = load_audio_measurement(FINAL_MP4)
    qa = {
        "status": "final_mp4_encoded_and_decoded",
        "picture_only_probe": picture_probe,
        "picture_only_decoded_frames": picture_frames,
        "final_mp4": str(FINAL_MP4),
        "file_size_bytes": FINAL_MP4.stat().st_size,
        "final_probe": final_probe,
        "final_decoded_frames": final_frames,
        "aac_ebu_r128": audio_report,
        "drive_uploaded": False,
        "share_link": None,
    }
    report_path = PROJECT_DIR / "production_audio" / "final_mp4_qa.json"
    report_path.write_text(json.dumps(qa, indent=2) + "\n", encoding="utf-8")
    print("[FINAL_QA_READY_FOR_DRIVE]", json.dumps(qa, indent=2), flush=True)
    print("[NEXT] Upload only this verified MP4 to the connected Google Drive and create its reader link.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
