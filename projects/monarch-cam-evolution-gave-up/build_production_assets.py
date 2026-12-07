#!/usr/bin/env python3
"""Build the locked 24 fps scene registry, chapter markers, captions, and frame-exact cue sheet.

Source: Monarch Cam Production Bible v1 (Google Drive ID 1ugCQc72be1Lo-WRF5ByR1UdPep6nvlse).
This script does not change, retime, or add scenes to the source tables.
"""
from __future__ import annotations
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FPS = 24
DURATION = 640.0
TOTAL_FRAMES = int(DURATION * FPS)
SOURCE = "Monarch Cam Production Bible v1 (2026-12-07)"

# All times below are scene-relative, end-exclusive, directly transcribed from Part 2.
SCENES = [
    {
        "id": "S0", "name": "COLD OPEN", "start": 0, "end": 70,
        "color_mode": "charcoal void -> amber hero -> clinical cyan X-ray -> title",
        "impossible_move": "Orbit through the tusk, then match-zoom through it into the title plane.",
        "shots": [
            {"start": 0, "end": 3, "camera": "Slow push-in (ease-out), black void", "subject": "Babirusa silhouette, amber rim, breathing jiggle", "fx": "Dust motes, vignette", "sound": "Sub drone + 60 bpm heartbeat", "story": "TEXT: THIS PIG... (mobile hook; before speech)"},
            {"start": 3, "end": 7, "camera": "SNAP zoom (2-frame punch)", "subject": "Clinical X-ray skin-peel sweep -> skull", "fx": "Scanline, bone glow", "sound": "Electric sweep + bass HIT exactly on peel", "story": "...IS GROWING ITS TUSKS INTO ITS OWN SKULL"},
            {"start": 7, "end": 14, "camera": "Orbit 60 degrees + push (impossible); dolly-zoom on realization", "subject": "Tusk-growth timelapse -> curves toward skull", "fx": "Restrained red contact glow (clinical only)", "sound": "Bone-creak riser -> sting exactly on contact", "story": "Shock peak; loop question is opened"},
            {"start": 14, "end": 20, "camera": "Match-zoom through tusk", "subject": "Title SLAM kinetic type", "fx": "Shockwave ring, dust burst", "sound": "BOOM exact on title + record scratch", "story": "TITLE: 5 ANIMALS EVOLUTION CLEARLY GAVE UP ON"},
            {"start": 20, "end": 40, "camera": "Five-beat whip montage; each 4-second beat contains a 1-second speed-ramp hit", "subject": "Five animal tease hits", "fx": "Whip transitions", "sound": "Custom whoosh peak 3 frames before each internal cut", "story": "TEXT: 25% MUSCLE / WRONG FOOD / SMOOTH BRAIN / CANNOT FLY / DEATH TUSKS"},
            {"start": 40, "end": 70, "camera": "Wide void -> dolly-zoom at 'the reason why'", "subject": "Hero settle with continuous breathing", "fx": "Vignette push; white flash at loop-open", "sound": "Silence 0.5s at 0:40; white-flash hit on cut", "story": "END LOOP OPENED -> why are they still winning?"}
        ]
    },
    {
        "id": "S1", "name": "SLOTH", "start": 70, "end": 170,
        "color_mode": "warm comedy / canopy gold",
        "impossible_move": "Infinite zoom into a fur fiber, resolving into the moth-and-algae garden.",
        "shots": [
            {"start": 0, "end": 14, "camera": "Crane-down (canopy -> sloth)", "subject": "Sloth hang + branch-sway physics", "fx": "Splat-forest option, sun shafts", "sound": "Pizzicato staccato", "story": "Loop opens: spec sheet"},
            {"start": 14, "end": 35, "camera": "Push -> X-ray peel; dolly-zoom at 1:24 realization", "subject": "Muscle compare: ghost vs actual 25%", "fx": "Split-screen stat", "sound": "Record-scratch at 'moths in fur'; HIT 'A QUARTER' on the reveal frame", "story": "The muscle budget is the first hard constraint"},
            {"start": 35, "end": 60, "camera": "INFINITE-ZOOM into fur", "subject": "Moth + algae garden macro", "fx": "Fiber parallax", "sound": "Custom skitter foley + speed-ramp whoosh", "story": "Comedy peak; no claim that algae feeding is universal"},
            {"start": 60, "end": 85, "camera": "Side X-ray transit", "subject": "30-day leaf journey counter", "fx": "Path glow", "sound": "Tick rhythm -> riser", "story": "A leaf takes up to 30 days to pass"},
            {"start": 85, "end": 100, "camera": "DOLLY-ZOOM turn -> rating slam", "subject": "Too boring to kill", "fx": "Warm gold", "sound": "Silence -> HIT 'F / RESULTS A'", "story": "Loop resolved: invisibility / low-energy niche"}
        ]
    },
    {
        "id": "S2", "name": "PANDA", "start": 170, "end": 280,
        "color_mode": "warm comedy / bamboo green-gold",
        "impossible_move": "Scale-shrink from mother's silhouette to a 1/900th newborn without changing the macro camera axis.",
        "shots": [
            {"start": 0, "end": 22, "camera": "Wide bamboo -> crunch close", "subject": "Eating comedy + bamboo flex physics", "fx": "Green-warm", "sound": "Crunch staccato", "story": "30% RE-HOOK: a bear on the wrong food"},
            {"start": 22, "end": 50, "camera": "Split X-ray compare; dolly-zoom at 3:12 re-hook", "subject": "Carnivore gut vs herbivore ghost", "fx": "Anatomy callouts kept minimal", "sound": "HIT 'NINETY-NINE PERCENT' on the stat reveal", "story": "99 percent bamboo; digestive limitation stays visible"},
            {"start": 50, "end": 72, "camera": "Scale-shrink; dolly-zoom on number", "subject": "Baby 'pink bean' (1/900th)", "fx": "Size grid", "sound": "Silence -> HIT the number", "story": "Birth-size contrast"},
            {"start": 72, "end": 98, "camera": "Macro orbit around wrist", "subject": "Pseudo-thumb bone highlight", "fx": "Bone glow pulse", "sound": "Warm acoustic turn", "story": "Spare wrist bone wraps around the problem"},
            {"start": 98, "end": 110, "camera": "Look-to-camera -> rating slam", "subject": "Panda holds bamboo; belly secondary motion", "fx": "Dust burst", "sound": "HIT 'D / SOMEHOW B'", "story": "Loop resolved: fake thumb"}
        ]
    },
    {
        "id": "S3", "name": "KOALA", "start": 280, "end": 385,
        "color_mode": "warm comedy -> clinical cyan -> warm refuge",
        "impossible_move": "Hero brain-morph zoom shifts from the smooth bean to its cortical comparison, then exits through eucalyptus leaves.",
        "shots": [
            {"start": 0, "end": 25, "camera": "Slow drift wide; dolly-zoom at 'be honest' beat", "subject": "Koala stillness + ear twitch", "fx": "Toxin molecules in red", "sound": "Music DROP at 'be honest'", "story": "Re-hook: the viewer suspected this one"},
            {"start": 25, "end": 55, "camera": "BRAIN MORPH zoom (hero); 0.7s silence before reveal", "subject": "Smooth <-> wrinkled morph", "fx": "Comparison grid", "sound": "Silence -> impact on reveal frame", "story": "Smooth brain comparison; no gore"},
            {"start": 55, "end": 85, "camera": "Clock + name slam", "subject": "20-hour sleep orbit", "fx": "Zzz particles", "sound": "Tick + HIT 'NO WATER'", "story": "Eucalyptus detox cost; 'no water' phrasing remains qualified"},
            {"start": 85, "end": 105, "camera": "Door-lock metaphor -> rating slam", "subject": "Koala occupies a food niche that excludes competitors", "fx": "Warm", "sound": "HIT 'F / B+... FOR NOW'", "story": "Loop resolved: monopoly food / poison fortress"}
        ]
    },
    {
        "id": "S4", "name": "KAKAPO", "start": 385, "end": 495,
        "color_mode": "desaturated emergency / one red accent -> sunrise warmth",
        "impossible_move": "Map timeline flips from island paradise to present-day threat while the camera passes through the same bird silhouette.",
        "shots": [
            {"start": 0, "end": 25, "camera": "Island wide -> waddle; dolly-zoom at 6:25 re-hook", "subject": "Walk + fat-jiggle physics", "fx": "Desaturation begins", "sound": "Soft -> tone-crash preparation", "story": "60% RE-HOOK: worst bird... and PERFECT"},
            {"start": 25, "end": 50, "camera": "FREEZE-FALL slow motion (ramp hero)", "subject": "Freeze -> topple -> soft puff landing; no harm", "fx": "Feather particles", "sound": "Silence -> soft thud + feather settle", "story": "Viral-moment candidate; flightless behavior shown safely"},
            {"start": 50, "end": 80, "camera": "Map timeline flip; impossible pass-through", "subject": "Predator-free paradise -> ship silhouette", "fx": "Grey grade", "sound": "Minor piano collapse", "story": "WE arrived; the environment changed"},
            {"start": 80, "end": 110, "camera": "Counter slam -> portrait", "subject": "DOC reports 325 kākāpō in September 2026; some chicks still unnamed", "fx": "Single red accent", "sound": "One heartbeat + piano note", "story": "Dated population context; rescue, not design disaster"}
        ]
    },
    {
        "id": "S5", "name": "BABIRUSA", "start": 495, "end": 595,
        "color_mode": "charcoal + amber hero returns; clinical cyan X-ray; warm release",
        "impossible_move": "Dolly-zoom through the curved tusk into a safe, clinical skull overlay; return through the same tusk into the wrestling tableau.",
        "shots": [
            {"start": 0, "end": 30, "camera": "Wallow hero (callback to 0:00 framing!)", "subject": "Babirusa turntable with breathing snout", "fx": "Amber rim returns", "sound": "Horror-light drone", "story": "Back to the pig; preserve 'some males' qualification"},
            {"start": 30, "end": 65, "camera": "Full tusk X-ray timelapse (hero); curved dolly-zoom", "subject": "Growth curve -> skull; intact exterior, no wound", "fx": "Restrained red contact glow", "sound": "Bone-creak riser -> light sting", "story": "Rare failure mode; not the typical outcome"},
            {"start": 65, "end": 100, "camera": "DOLLY-ZOOM on 'exception not rule' -> tusk-lock duel", "subject": "Tusk wear story + safe wrestling (no injury)", "fx": "Warm", "sound": "Relief chord + HIT 'E / STILL HERE'; 9:36 re-hook window opens", "story": "Loop resolved; next-tease window opens at 9:36"}
        ]
    },
    {
        "id": "S6", "name": "OUTRO", "start": 595, "end": 640,
        "color_mode": "sunrise emotional / warm gold",
        "impossible_move": "One continuous pull-back from the returning babirusa through the five-animal X-ray lineup into the final two-element end-card plane.",
        "shots": [
            {"start": 0, "end": 25, "camera": "Pull-back -> five X-ray lineup", "subject": "All five heroes; continuous breathing and appendage lag", "fx": "Sunrise grade", "sound": "Theme motif", "story": "MAIN LOOP RESOLVED: evolution does ENOUGH"},
            {"start": 25, "end": 40, "camera": "Dark chamber door crack", "subject": "Beetle + spray-pop teaser (no injury)", "fx": "Muffled flash", "sound": "POP + sub drop", "story": "NEXT LOOP: bombardier + subscribe"},
            {"start": 40, "end": 45, "camera": "End-card; return to S0 lens/subject silhouette", "subject": "Two elements + subscribe", "fx": "None beyond sunrise rim", "sound": "Theme tail", "story": "All loops closed"}
        ]
    }
]

# Source chapter points from Part 1. ffmetadata uses milliseconds, chapter indices are frame-exact.
CHAPTERS = [
    (0, "The pig piercing its own skull"),
    (70, "The laziest build ever"),
    (170, "The bear that chose wrong"),
    (280, "The brain that gave up"),
    (385, "The bird that freezes instead of flying"),
    (495, "Why 'bad design' keeps winning"),
]

# Brief-specified visual keyword cards (not full verbatim subtitles); 2-3 words per card.
CAPTIONS = [
    (0, 3, "THIS PIG"), (3, 7, "SOME MALES"), (7, 14, "TUSKS REACH SKULL"),
    (14, 15.5, "FIVE ANIMALS"), (15.5, 17.0, "EVOLUTION"), (17.0, 20, "GAVE UP ON"),
    (20, 24, "25-30% BODY MASS"), (24, 28, "WRONG FOOD"), (28, 32, "BRAIN SHAPE"), (32, 36, "CANNOT FLY"), (36, 40, "TUSK FAILURE MODE"),
    (40, 45, "STILL HERE"), (55, 60, "THE REASON WHY"),
    (70, 84, "SPEC SHEET"), (84, 105, "25-30% BODY MASS"), (105, 130, "MOTHS IN FUR"), (130, 155, "MAX 30 DAYS"), (155, 162, "TOO BORING"), (162, 170, "F / RESULTS A"),
    (170, 192, "WRONG FOOD"), (192, 220, "99% BAMBOO"), (220, 242, "ABOUT 1:900"), (242, 268, "FAKE THUMB"), (268, 280, "D / SOMEHOW B"),
    (280, 305, "BE HONEST"), (305, 335, "BRAIN SHAPE"), (335, 365, "UP TO 20H"), (365, 378, "POISON FORTRESS"), (378, 385, "F / B+ NOW"),
    (385, 410, "CANNOT FLY"), (410, 435, "FREEZE THEN FALL"), (435, 465, "WE ARRIVED"), (465, 495, "RESCUE NOT DESIGN"),
    (495, 525, "PIG RETURNS"), (525, 560, "SOME MALES"), (560, 576, "EXCEPTION NOT RULE"), (576, 584, "STILL HERE"), (584, 595, "E / STILL HERE"),
    (595, 620, "EVOLUTION DOES ENOUGH"), (620, 635, "BOILING EXPLOSION"), (635, 640, "SUBSCRIBE NOW")
]

# Every explicitly marked reveal/impact beat gets a 250% -> 25% visual speed ramp and a frame-locked hit.
# Riser duration is 2 seconds, within the bible's 1-3 second requirement.
IMPACTS = [
    (3, "xray_peel_reveal"), (7, "tusk_contact_reveal"), (14, "title_slam"),
    (20, "tease_muscle"), (24, "tease_wrong_food"), (28, "tease_smooth_brain"), (32, "tease_flightless"), (36, "tease_tusks"),
    (84, "sloth_quarter_stat"), (105, "moth_algae_macro"), (155, "sloth_rating"),
    (192, "panda_rehook"), (220, "panda_birth_scale"), (268, "panda_rating"),
    (280, "koala_rehook"), (305, "brain_morph_reveal"), (335, "koala_sleep_stat"), (365, "koala_rating"),
    (385, "kakapo_rehook"), (410, "freeze_fall_landing"), (435, "paradise_to_ship_turn"), (465, "kakapo_population"),
    (560, "babirusa_exception_not_rule"), (576, "rehook_90_percent"),
    (595, "main_loop_resolution"), (620, "bombardier_tease"), (635, "end_card")
]

# Marked silence windows from the scene tables, all absolute film times.
SILENCES = [
    (40.0, 0.5, "S0 loop-open silence"),
    (155.0, 0.5, "S1 rating-slam silence"),
    (220.0, 0.5, "S2 baby-size stat silence"),
    (305.0, 0.7, "S3 brain-reveal silence"),
    (410.0, 0.5, "S4 freeze-fall silence"),
]


def frame(seconds: float) -> int:
    return int(round(seconds * FPS))


def build_registry() -> dict:
    out = {
        "source": SOURCE,
        "title": "5 Animals Evolution Clearly Gave Up On",
        "delivery": {"width": 1920, "height": 1080, "fps": FPS, "duration_sec": DURATION,
                     "total_frames": TOTAL_FRAMES, "aspect": "16:9", "video_codec": "H.264 High, yuv420p, BT.709",
                     "audio_target": "EBU R128 -14 LUFS; supplied VO target -14 dB; music bed -32 dB"},
        "scenes": [],
        "rehooks_sec": [192, 385, 576],
        "safety": ["Clinical X-ray visualization only; no gore, blood, or wounds.",
                   "No animal harm; kakapo fall is a soft, controlled comedic landing.",
                   "Tusk-lock duel is non-contact wrestling, not an injury sequence.",
                   "Design-rating cards are entertainment opinions, not scientific ratings."],
        "voiceover": {
            "status": "all seven clips freshly generated from the current script; exact 640-second assembly and mastered lossless audio complete; acoustic ASR review inconclusive",
            "track_space_db": -14,
            "language": "en",
            "voice_id": "voice-00",
            "generated_scene_clips": ["S0", "S1", "S2", "S3", "S4", "S5", "S6"],
            "missing_scene_clips": [],
            "script_mismatch_scene_clips": [],
            "script_text_source": "vo_script.md",
            "transcript_qa_status": "audio generated from exact approved script text; local ASR was too inaccurate for word-for-word acoustic verification",
            "outro_full_text_preserved": True,
            "outro_tempo_fit_ratio": 1.02,
            "voice_track_path": "production_audio/voice_track_48k.flac",
            "master_path": "production_audio/evolution_master_audio.flac",
            "master_integrated_lufs": -14.02,
            "master_true_peak_db": -1.0,
            "clip_sample_rate_hz": 24000,
            "clip_channels": 1,
            "clip_duration_sec": {"S0": 44.32, "S1": 63.12, "S2": 67.08, "S3": 64.28, "S4": 77.0, "S5": 47.84, "S6": 44.84},
            "slot_overrun_sec_before_silence_trim": {}
        }
    }
    previous_scene_end = 0
    for scene in SCENES:
        abs_start = scene["start"]
        abs_end = scene["end"]
        assert abs_start == previous_scene_end, (scene["id"], abs_start, previous_scene_end)
        previous_scene_end = abs_end
        s = {k: v for k, v in scene.items() if k != "shots"}
        s["start_sec"] = abs_start
        s["end_sec"] = abs_end
        s["start_frame"] = frame(abs_start)
        s["end_frame"] = frame(abs_end) - 1
        s["shots"] = []
        local_prev = 0
        for idx, shot in enumerate(scene["shots"], 1):
            assert shot["start"] == local_prev, (scene["id"], shot["start"], local_prev)
            local_prev = shot["end"]
            global_start = abs_start + shot["start"]
            global_end = abs_start + shot["end"]
            s["shots"].append({
                "id": f"{scene['id']}_{idx:02d}",
                "start_sec": global_start,
                "end_sec": global_end,
                "start_frame": frame(global_start),
                "end_frame": frame(global_end) - 1,
                "duration_frames": frame(global_end) - frame(global_start),
                "camera": shot["camera"],
                "subject_animation": shot["subject"],
                "fx": shot["fx"],
                "sound": shot["sound"],
                "story_beat": shot["story"],
                "color_mode": scene["color_mode"],
                "motion_contract": {"curved_easing": True, "shutter_degrees": 180,
                                    "micro_motion": True, "impact_speed_ramp": "250% -> 25% where marked"}
            })
        assert local_prev == (abs_end - abs_start), (scene["id"], local_prev, abs_end - abs_start)
        out["scenes"].append(s)
    assert previous_scene_end == DURATION
    assert out["scenes"][0]["start_frame"] == 0
    assert out["scenes"][-1]["end_frame"] == TOTAL_FRAMES - 1
    return out


def write_caption_tracks():
    lines = ["WEBVTT", "", "NOTE Keyword captions only, per Production Bible: 2-3 words, lower safe zone.", ""]
    srt = []
    for i, (t0, t1, text) in enumerate(CAPTIONS, 1):
        start_frame = frame(t0)
        end_frame = max(start_frame, frame(t1) - 1)
        start = start_frame / FPS
        end = (end_frame + 1) / FPS
        def stamp(t):
            ms = int(round(t * 1000))
            hh, rem = divmod(ms, 3_600_000)
            mm, rem = divmod(rem, 60_000)
            ss, msec = divmod(rem, 1000)
            return f"{hh:02d}:{mm:02d}:{ss:02d}.{msec:03d}"
        lines += [f"{stamp(start)} --> {stamp(end)}", text, ""]
        srt.append(f"{i}\n{stamp(start).replace('.', ',')} --> {stamp(end).replace('.', ',')}\n{text}\n")
    (ROOT / "captions.vtt").write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "captions.srt").write_text("\n".join(srt), encoding="utf-8")


def write_chapters():
    rows = [";FFMETADATA1"]
    csv_rows = []
    for idx, (start_s, title) in enumerate(CHAPTERS):
        start_ms = int(round(start_s * 1000))
        end_ms = int(round((CHAPTERS[idx + 1][0] if idx + 1 < len(CHAPTERS) else DURATION) * 1000))
        rows += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={start_ms}", f"END={end_ms}", f"title={title}"]
        csv_rows.append((start_s, frame(start_s), title))
    (ROOT / "chapters.ffmeta").write_text("\n".join(rows) + "\n", encoding="utf-8")
    with (ROOT / "chapters.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["timecode", "frame", "title"])
        for sec, fr, title in csv_rows:
            writer.writerow([f"{int(sec//60)}:{int(sec%60):02d}", fr, title])


def write_cues():
    cues = []
    registry = build_registry()
    for scene in registry["scenes"]:
        for shot in scene["shots"]:
            if shot["start_frame"] > 0:
                cut = shot["start_frame"]
                cues.append({"type": "whoosh_peak", "frame": cut - 3, "time_sec": round((cut - 3) / FPS, 6),
                             "cut_frame": cut, "note": f"peak 3 frames before {shot['id']} cut"})
    silence_events = {frame(sec) for sec, _, _ in SILENCES}
    for sec, event in IMPACTS:
        f = frame(sec)
        cues.append({"type": "impact_hit", "frame": f, "time_sec": sec, "event": event,
                     "ramp_start_frame": max(0, f - 12), "impact_frame": f, "ramp_end_frame": f + 12,
                     "speed_profile": "250% approach -> 25% at reveal -> curved recovery"})
        if f not in silence_events:
            cues.append({"type": "riser", "start_frame": max(0, f - 48), "end_frame": f,
                         "start_sec": round(max(0, f - 48) / FPS, 6), "end_sec": sec,
                         "duration_frames": min(48, f), "event": event, "note": "2-second rise ends on reveal cut with impact"})
    for sec, dur, label in SILENCES:
        hit_f = frame(sec)
        whoosh_peak_f = hit_f - 3
        # Preserve a full silent window, then the mandatory -20 dB whoosh peak 3 frames before cut.
        start_f = max(0, hit_f - frame(dur) - 3)
        end_f = whoosh_peak_f
        cues.append({"type": "silence", "start_frame": start_f, "end_frame": end_f,
                     "start_sec": round(start_f / FPS, 6), "end_sec": round(end_f / FPS, 6),
                     "label": label, "duration_frames": end_f - start_f,
                     "note": "silence ends before the mandatory pre-cut whoosh peak"})
    cues.sort(key=lambda row: (row.get("frame", row.get("start_frame", 0)), row["type"]))
    (ROOT / "cue_sheet.json").write_text(json.dumps({"fps": FPS, "cues": cues}, indent=2) + "\n", encoding="utf-8")
    with (ROOT / "cue_sheet.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = ["type", "frame", "time_sec", "cut_frame", "start_frame", "end_frame", "event", "label", "note", "ramp_start_frame", "impact_frame", "ramp_end_frame", "speed_profile"]
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(cues)


def main():
    registry = build_registry()
    (ROOT / "scene_registry.json").write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (ROOT / "render_manifest.json").write_text(json.dumps(registry["delivery"], indent=2) + "\n", encoding="utf-8")
    write_caption_tracks()
    write_chapters()
    write_cues()
    print(f"Built {len(registry['scenes'])} scenes / {sum(len(s['shots']) for s in registry['scenes'])} exact table beats")
    print(f"Locked {TOTAL_FRAMES} frames at {FPS} fps ({DURATION:.1f}s), contiguous 0..{TOTAL_FRAMES-1}")
    print(f"Captions: {len(CAPTIONS)} | Rehooks: {registry['rehooks_sec']} | impact beats: {len(IMPACTS)}")

if __name__ == "__main__":
    main()
