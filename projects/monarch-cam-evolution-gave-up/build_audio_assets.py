#!/usr/bin/env python3
"""Generate bespoke, frame-addressed SFX/music stems for the film.

No stock SFX are loaded. With no provided VO file, this writes separate stems only and does
not claim to be the final -14 LUFS master. Example:
  .venv/bin/python3 build_audio_assets.py --scene S0
  .venv/bin/python3 build_audio_assets.py --all --vo /path/to/voice-00-640s.wav
"""
from __future__ import annotations
import argparse
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parents[1]
sys.path.insert(0, str(REPO_ROOT / "sdk"))
from monarch_blender_v16.eargasm_sfx_engine import (
    SR, add_clip, bpf_sos, build_cinematic_tension_bed, env_attack_decay,
    lpf_sos, master_v17_soundtrack, pan_stereo,
    synth_asmr_dewdrop, synth_asmr_heartbeat, synth_asmr_silk_molt_peel,
    synth_chitin_gear_click, synth_horology_tick, synth_macro_dive_whoosh,
    synth_matchcut_shimmer, synth_resilin_tension_riser, synth_tarsal_landing,
)

REGISTRY = json.loads((PROJECT_DIR / "scene_registry.json").read_text(encoding="utf-8"))
FPS = int(REGISTRY["delivery"]["fps"])
CUES = json.loads((PROJECT_DIR / "cue_sheet.json").read_text(encoding="utf-8"))["cues"]
SILENCES = [c for c in CUES if c["type"] == "silence"]
BUILD_DIR = Path(os.environ.get("MONARCH_EVOLUTION_BUILD", "/tmp/monarch_cam_evolution_build"))


def custom_record_scratch(seed=701, duration=.32):
    """A warm, deliberately narrow, non-library record-scratch built from filtered noise and a glide."""
    rng = np.random.default_rng(seed)
    n = int(duration * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = bpf_sos(rng.standard_normal(n), 230.0, 1650.0)
    f = 150.0 + 95.0 * np.sin(np.pi * t / max(duration, 1e-3))
    glide = np.sin(2 * np.pi * np.cumsum(f) / SR)
    env = env_attack_decay(n, .012, .10)
    mono = lpf_sos(np.tanh((.55 * noise + .45 * glide) * env * 1.3), 1950.0)
    return pan_stereo(mono * .7, .0)


def custom_bone_creak(seed=1707, duration=1.0):
    """Resonant low bone/wood strain with two rubbing partials; no harsh metallic sizzle."""
    rng = np.random.default_rng(seed)
    n = int(duration * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / max(duration, 1e-3)
    f1 = 58.0 + 110.0 * u**1.6
    f2 = 97.0 + 74.0 * u**1.3
    phase1 = 2 * np.pi * np.cumsum(f1) / SR
    phase2 = 2 * np.pi * np.cumsum(f2) / SR
    scrape = bpf_sos(rng.standard_normal(n), 160.0, 980.0)
    env = (np.sin(np.pi * np.clip(u, 0, 1)) ** .75) * (.78 + .22 * np.sin(2*np.pi*5.2*t))
    mono = lpf_sos(np.tanh((.42*np.sin(phase1) + .22*np.sin(phase2) + .30*scrape) * env), 1450.0)
    return pan_stereo(mono * .66, np.linspace(-.18, .22, n))


def custom_feather_puff(seed=450, duration=.32):
    rng = np.random.default_rng(seed)
    n = int(duration * SR)
    raw = bpf_sos(rng.standard_normal(n), 120.0, 1450.0)
    env = env_attack_decay(n, .016, .13)
    low = np.sin(2*np.pi*62.0*np.arange(n)/SR) * env_attack_decay(n, .01, .11) * .35
    mono = lpf_sos(np.tanh((raw*.5 + low) * env), 1550.0)
    return pan_stereo(mono * .68, .22)


def custom_impact(seed=301, kind="body"):
    if kind == "soft":
        return synth_tarsal_landing(np.random.default_rng(seed), pan=0.0)
    if kind == "wood":
        return synth_chitin_gear_click(np.random.default_rng(seed), 310.0, pan=0.0)
    if kind == "bone":
        return custom_bone_creak(seed, .46)
    if kind == "feather":
        return custom_feather_puff(seed)
    if kind == "pop":
        clip = synth_asmr_heartbeat(.85)
        return clip[:int(.28*SR)]
    return synth_tarsal_landing(np.random.default_rng(seed), pan=0.0)


def set_peak_db(clip: np.ndarray, target_db: float) -> np.ndarray:
    peak = float(np.max(np.abs(clip))) if clip.size else 0.0
    if peak < 1e-9:
        return clip
    return clip * (10.0 ** (target_db / 20.0) / peak)


def mix_to_range(scene_id: str):
    for scene in REGISTRY["scenes"]:
        if scene["id"] == scene_id:
            return scene["start_sec"], scene["end_sec"]
    raise ValueError(scene_id)


def create_stems(start_sec: float, end_sec: float, scene_id: str | None):
    duration = end_sec - start_sec
    n = int(round(duration * SR))
    sfx = np.zeros((n, 2), dtype=np.float64)
    bed = build_cinematic_tension_bed(duration)
    if bed.shape != (n, 2):
        bed = np.resize(bed, (n, 2))
    # Lock the underscore bed to -32 dBFS RMS for the supplied brief.
    rms = float(np.sqrt(np.mean(bed * bed) + 1e-12))
    bed *= (10 ** (-32.0 / 20.0)) / max(rms, 1e-8)

    def add_local(clip, global_onset, peak_db, gain=1.0):
        local_onset = global_onset - start_sec
        if local_onset < -1.0 or local_onset > duration:
            return
        add_clip(sfx, set_peak_db(clip, peak_db), max(0.0, local_onset), gain=gain, sr=SR)

    # Custom whooshes: every cut's peak is exactly three frames before the cut.
    for idx, cue in enumerate(CUES):
        if cue["type"] != "whoosh_peak":
            continue
        peak_sec = cue["frame"] / REGISTRY["delivery"]["fps"]
        if start_sec <= peak_sec <= end_sec:
            clip = synth_macro_dive_whoosh(np.random.default_rng(8300 + idx), dur=.56, pan_dir=1.0 if idx % 2 else -1.0)
            add_local(clip, peak_sec - .28, -20.0, gain=1.0)

    # Frame-exact impact point -> unique timbre per story beat.
    for idx, cue in enumerate(CUES):
        if cue["type"] != "impact_hit":
            continue
        hit_sec = cue["time_sec"]
        if not (start_sec <= hit_sec <= end_sec):
            continue
        label = cue["event"]
        kind = "bone" if any(k in label for k in ("tusk", "brain", "exception")) else (
            "feather" if "freeze" in label or "kakapo" in label else (
            "wood" if "stat" in label or "rating" in label else "soft"))
        clip = custom_impact(4000 + idx, kind)
        add_local(clip, hit_sec, -14.0, gain=1.0)

    # The source bible names one bespoke two-second riser before non-silence reveals.
    for idx, cue in enumerate(CUES):
        if cue["type"] != "riser":
            continue
        if not (start_sec <= cue["end_sec"] <= end_sec):
            continue
        clip = custom_bone_creak(7000 + idx, duration=cue["duration_frames"] / FPS)
        add_local(clip, cue["start_sec"], -26.0, gain=1.0)

    # Cold-open heartbeat, electric scan, title scratch, species-specific cues and outro motif.
    if scene_id == "S0":
        add_local(synth_asmr_heartbeat(1.0), 0.0, -18.0)
        add_local(synth_macro_dive_whoosh(np.random.default_rng(702), dur=.42, pan_dir=1), 2.72, -20.0)
        add_local(custom_record_scratch(703, .34), 14.02, -18.0)
        # Five 4-second teaser beats retain the table's five one-second accent hits.
        for i, t in enumerate((20, 24, 28, 32, 36)):
            add_local(synth_chitin_gear_click(np.random.default_rng(710+i), 285+i*26, pan=(-.35 + .17*i)), float(t), -14.0)
        add_local(synth_asmr_heartbeat(.72), 39.0, -21.0)
    elif scene_id == "S1":
        for i, t in enumerate((70.4, 73.0, 76.2, 79.0)):
            add_local(synth_horology_tick(np.random.default_rng(720+i), .98 + .01*i, pan=-.25+.12*i), t, -22.0)
        add_local(custom_record_scratch(730, .25), 104.85, -19.0)
        add_local(synth_asmr_dewdrop(np.random.default_rng(731), 290, pan=.28), 107.0, -22.0)
        add_local(synth_resilin_tension_riser(1.7), 151.0, -26.0)
    elif scene_id == "S2":
        for i, t in enumerate((171.0, 173.2, 175.4, 177.6, 180.0)):
            add_local(synth_chitin_gear_click(np.random.default_rng(740+i), 290+i*18, pan=-.24+.12*i), t, -22.0)
        add_local(custom_record_scratch(750, .32), 191.0, -19.0)
        add_local(synth_matchcut_shimmer(np.random.default_rng(751), .74), 242.0, -24.0)
    elif scene_id == "S3":
        add_local(synth_asmr_heartbeat(.8), 279.0, -20.0)
        for i, t in enumerate((336, 339, 342, 345, 348, 351)):
            add_local(synth_horology_tick(np.random.default_rng(760+i), 1.0, pan=-.3+.12*i), t, -23.0)
        add_local(synth_asmr_dewdrop(np.random.default_rng(770), 265, pan=.2), 356.5, -22.0)
    elif scene_id == "S4":
        add_local(custom_feather_puff(780), 410.0, -14.0)
        add_local(synth_matchcut_shimmer(np.random.default_rng(781), .8), 435.0, -22.0)
        add_local(synth_asmr_heartbeat(.85), 465.0, -17.0)
    elif scene_id == "S5":
        add_local(custom_bone_creak(790, 1.4), 523.6, -26.0)
        add_local(synth_asmr_silk_molt_peel(np.random.default_rng(791), dur=1.5), 533.0, -22.0)
        add_local(synth_matchcut_shimmer(np.random.default_rng(792), .72), 560.0, -19.0)
    elif scene_id == "S6":
        add_local(synth_matchcut_shimmer(np.random.default_rng(800), 1.2), 595.0, -22.0)
        add_local(custom_impact(801, "pop"), 620.0, -14.0)
        add_local(synth_asmr_heartbeat(.8), 619.70, -22.0)
        add_local(synth_matchcut_shimmer(np.random.default_rng(802), 1.35), 635.0, -24.0)

    # Silence weapons mute the SFX and score bus. VO, when supplied, remains independent.
    for silence in SILENCES:
        a = max(start_sec, silence["start_frame"] / FPS)
        b = min(end_sec, silence["end_frame"] / FPS)
        if b <= a:
            continue
        i0, i1 = int(round((a-start_sec)*SR)), int(round((b-start_sec)*SR))
        sfx[i0:i1] = 0.0
        bed[i0:i1] = 0.0
    return sfx.astype(np.float32), bed.astype(np.float32)


def load_voice(path: str, duration: float):
    voice, sr_in = sf.read(path, always_2d=True, dtype="float32")
    mono = voice.mean(axis=1, dtype=np.float32)
    if sr_in != SR:
        from math import gcd
        g = gcd(SR, sr_in)
        mono = resample_poly(mono, SR // g, sr_in // g).astype(np.float32)
    n = int(round(duration * SR))
    out = np.zeros(n, dtype=np.float32)
    count = min(n, len(mono))
    # The supplied VO track is fader-locked at -14 dB before the global EBU R128 master.
    out[:count] = mono[:count] * (10.0 ** (-14.0 / 20.0))
    return out


def save_wav(path: Path, audio: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), audio, SR, subtype="PCM_24")


def read_voice_segment(src: sf.SoundFile, scene: dict) -> np.ndarray:
    """Read only one scene's mono VO samples from the already-conformed 48 kHz track."""
    if src.samplerate != SR:
        raise ValueError(f"Assembled VO must be {SR} Hz; got {src.samplerate} Hz")
    if src.channels not in (1, 2):
        raise ValueError(f"Expected mono/stereo VO, got {src.channels} channels")
    start = int(round(float(scene["start_sec"]) * SR))
    count = int(round((float(scene["end_sec"]) - float(scene["start_sec"])) * SR))
    src.seek(start)
    data = src.read(count, dtype="float32", always_2d=True)
    if len(data) != count:
        raise ValueError(f"VO track ended early while reading {scene['id']}: {len(data)} of {count} samples")
    mono = data.mean(axis=1, dtype=np.float32)
    return mono * np.float32(10.0 ** (-14.0 / 20.0))


def concatenate_wavs(paths: list[Path], out_path: Path, expected_duration: float):
    """Concatenate same-format WAVs with bounded memory, verifying exact total length."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    expected_frames = int(round(expected_duration * SR))
    written = 0
    with sf.SoundFile(str(out_path), mode="w", samplerate=SR, channels=2,
                      format="WAV", subtype="PCM_24") as dst:
        for path in paths:
            with sf.SoundFile(str(path), mode="r") as src:
                if src.samplerate != SR or src.channels != 2:
                    raise ValueError(f"Expected stereo {SR} Hz scene master: {path}")
                while True:
                    block = src.read(SR * 10, dtype="float32", always_2d=True)
                    if not len(block):
                        break
                    dst.write(block)
                    written += len(block)
    if written != expected_frames:
        raise ValueError(f"Concatenated {written} samples; expected {expected_frames} for {expected_duration}s")


def ffmpeg_loudnorm_pass(ffmpeg: Path, source: Path, destination: Path | None = None) -> dict:
    """Measure EBU R128 in a streaming FFmpeg pass and optionally apply its measured correction."""
    first = subprocess.run(
        [str(ffmpeg), "-hide_banner", "-nostats", "-i", str(source),
         "-map", "0:a:0", "-vn", "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    if first.returncode:
        raise RuntimeError(f"FFmpeg loudness measurement failed: {first.stderr[-3000:]}")
    blocks = re.findall(r"\{[^{}]*\}", first.stderr, flags=re.S)
    if not blocks:
        raise RuntimeError(f"No loudnorm JSON in FFmpeg output: {first.stderr[-3000:]}")
    measured = json.loads(blocks[-1])
    input_i = float(measured["input_i"])
    input_tp = float(measured["input_tp"])
    input_lra = float(measured["input_lra"])
    input_thresh = float(measured["input_thresh"])
    offset = float(measured["target_offset"])
    result = {
        "measured_input_lufs": input_i,
        "measured_input_true_peak_db": input_tp,
        "measured_input_lra_lu": input_lra,
        "target_lufs": -14.0,
        "target_true_peak_db": -1.0,
        "normalization_applied": False,
    }
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        filter_arg = (
            "loudnorm=I=-14:TP=-1:LRA=11:"
            f"measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
            f"measured_thresh={input_thresh}:offset={offset}:linear=true:print_format=json"
        )
        output_codec = ["-c:a", "flac", "-compression_level", "8"] if destination.suffix.lower() == ".flac" else ["-c:a", "pcm_s24le"]
        second = subprocess.run(
            [str(ffmpeg), "-hide_banner", "-nostats", "-y", "-i", str(source),
             "-map", "0:a:0", "-vn", "-af", filter_arg, "-ar", str(SR), "-ac", "2", *output_codec, str(destination)],
            capture_output=True, text=True, check=False,
        )
        if second.returncode or not destination.is_file() or destination.stat().st_size == 0:
            raise RuntimeError(f"FFmpeg loudnorm render failed: {second.stderr[-3000:]}")
        blocks = re.findall(r"\{[^{}]*\}", second.stderr, flags=re.S)
        if blocks:
            output_stats = json.loads(blocks[-1])
            result["output_lufs"] = float(output_stats.get("output_i", input_i))
            result["output_true_peak_db"] = float(output_stats.get("output_tp", input_tp))
        else:
            result["output_lufs"] = input_i
            result["output_true_peak_db"] = input_tp
        result["normalization_applied"] = True
    else:
        result["output_lufs"] = input_i
        result["output_true_peak_db"] = input_tp
    return result


def master_all_scenes_streaming(vo_path: Path, out_dir: Path):
    """Master VO scene-by-scene to avoid allocating the whole 640s mix in RAM."""
    ffmpeg = Path(os.environ.get(
        "FFMPEG_BIN",
        REPO_ROOT / ".venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2",
    ))
    if not ffmpeg.is_file():
        raise FileNotFoundError(f"Bundled FFmpeg not found: {ffmpeg}")
    duration = float(REGISTRY["delivery"]["duration_sec"])
    scene_sfx, scene_beds, scene_mixes = [], [], []
    scene_reports = {}
    scene_mix_dir = out_dir / "scene_masters"
    scene_mix_dir.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(str(vo_path), mode="r") as voice:
        if voice.samplerate != SR or voice.frames != int(round(duration * SR)):
            raise ValueError(f"VO must be exactly {duration}s at {SR} Hz before mixing")
        for scene in REGISTRY["scenes"]:
            sid = scene["id"]
            start, end = float(scene["start_sec"]), float(scene["end_sec"])
            sfx, bed = create_stems(start, end, sid)
            sfx_path = out_dir / f"{sid}_custom_sfx.wav"
            bed_path = out_dir / f"{sid}_music_bed.wav"
            save_wav(sfx_path, sfx)
            save_wav(bed_path, bed)
            scene_sfx.append(sfx_path)
            scene_beds.append(bed_path)

            dry_vo = read_voice_segment(voice, scene)
            mix_path = scene_mix_dir / f"{sid}_master.wav"
            report = master_v17_soundtrack(
                dry_vo, sfx, bed, str(mix_path), target_lufs=-14.0,
                fade_in_sec=0.05 if sid == "S0" else 0.0,
                fade_out_sec=0.18 if sid == "S6" else 0.0,
            )
            scene_reports[sid] = report
            scene_mixes.append(mix_path)
            print(f"[SCENE MASTER] {sid} {end-start:.1f}s | {report['integrated_lufs']:.2f} LUFS | "
                  f"TP {report['true_peak_db']:.2f} dB | {mix_path}", flush=True)
            del dry_vo, sfx, bed

    # Keep useful full-length stems and the unadjusted joined mix without large in-memory arrays.
    concatenate_wavs(scene_sfx, out_dir / "full_custom_sfx.wav", duration)
    concatenate_wavs(scene_beds, out_dir / "full_music_bed.wav", duration)
    raw_mix = out_dir / "evolution_master_audio_pre_global_loudnorm.wav"
    concatenate_wavs(scene_mixes, raw_mix, duration)

    final_mix = out_dir / "evolution_master_audio.flac"
    global_stats = ffmpeg_loudnorm_pass(ffmpeg, raw_mix, final_mix)
    report = {
        "status": "mastered_streaming_scene_by_scene",
        "out_audio": str(final_mix),
        "format": "FLAC (lossless PCM_24)",
        "duration_sec": duration,
        "sample_rate_hz": SR,
        "channels": 2,
        "voice_id": REGISTRY.get("voiceover", {}).get("voice_id"),
        "scene_reports": scene_reports,
        "global_ebu_r128": global_stats,
        "music_bed_dbfs_target": -32.0,
        "vo_fader_db": -14.0,
        "note": "Scene DSP was run per locked scene to stay within memory; the concatenated 640s program was measured and normalized to -14 LUFS / -1 dBTP in a streaming FFmpeg pass.",
    }
    (out_dir / "audio_master_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("[MASTER]", json.dumps(report, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scene", choices=[s["id"] for s in REGISTRY["scenes"]])
    group.add_argument("--all", action="store_true")
    parser.add_argument("--vo", type=Path, default=None, help="full 640-second English VO file when available")
    parser.add_argument("--out", type=Path, default=BUILD_DIR / "audio")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    selected = REGISTRY["scenes"] if args.all else [next(s for s in REGISTRY["scenes"] if s["id"] == args.scene)]
    if args.all and args.vo:
        master_all_scenes_streaming(args.vo, args.out)
        print(f"Wrote custom stems and final master under {args.out}")
        return
    all_sfx, all_bed = [], []
    for scene in selected:
        a, b = scene["start_sec"], scene["end_sec"]
        sfx, bed = create_stems(a, b, scene["id"])
        save_wav(args.out / f"{scene['id']}_custom_sfx.wav", sfx)
        save_wav(args.out / f"{scene['id']}_music_bed.wav", bed)
        all_sfx.append(sfx)
        all_bed.append(bed)
        print(f"[AUDIO] {scene['id']} {b-a:.1f}s | music RMS={20*math.log10(float(np.sqrt(np.mean(bed*bed))+1e-12)):.2f} dBFS | SFX peak={20*math.log10(float(np.max(np.abs(sfx))+1e-12)):.2f} dBFS", flush=True)
    if args.all:
        sfx = np.concatenate(all_sfx, axis=0).astype(np.float32, copy=False)
        bed = np.concatenate(all_bed, axis=0).astype(np.float32, copy=False)
        # Scene arrays are now contiguous; release the list references before mastering the 640s mix.
        del all_sfx, all_bed
        if args.vo:
            vo = load_voice(str(args.vo), REGISTRY["delivery"]["duration_sec"])
            master_path = args.out / "evolution_master_audio.wav"
            report = master_v17_soundtrack(vo, sfx, bed, str(master_path), target_lufs=-14.0)
            (args.out / "audio_master_report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
            print("[MASTER]", json.dumps(report, indent=2), flush=True)
        else:
            save_wav(args.out / "full_custom_sfx.wav", sfx)
            save_wav(args.out / "full_music_bed.wav", bed)
            (args.out / "audio_master_report.json").write_text(json.dumps({
                "status": "stems_only_vo_pending",
                "duration_sec": REGISTRY["delivery"]["duration_sec"],
                "vo_track": "not mixed: no approved full-duration voice-00 stem verified",
                "vo_target_fader_db": -14.0,
                "music_bed_dbfs": -32.0,
                "master_loudness": "not measured; final EBU R128 -14 LUFS mix waits for VO"
            }, indent=2)+"\n", encoding="utf-8")
    else:
        if args.vo:
            raise SystemExit("--vo is accepted only with --all so duration and final mix remain exact")
    print(f"Wrote custom stems under {args.out}")

if __name__ == "__main__":
    main()
