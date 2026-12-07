# Wet Leaf — delivery audit (90 s, 1920×1080, 24 fps)

**File:** `wet-leaf-90s-audit.mp4` · 30 342 501 B · 90.00 s · 2 160 frames · H.264 High + AAC-LC 48 kHz
**Picture:** bit-identical to the previously delivered cut — frames 0 / 240 / 900 / 2100 were
decoded from both files and hashed: same MD5. Only the audio was re-mastered.
**Why a re-master:** the shipped mix measured −11.30 LUFS and +1.67 dBTP against a −14 LUFS /
≤ −1 dBTP spec, with a loudness range of 13.3 LU. Three independent filters agreed
(`ebur128`, `loudnorm`, `volumedetect`). The figure recorded at delivery (−14.5 / −2.3) did
not describe the file that shipped.

## Audio, before and after

| measure | shipped | this master | target |
|---|---|---|---|
| integrated loudness | −11.30 LUFS | **−14.08 LUFS** | −14 ± 1.5 |
| true peak | +1.67 dBTP | **−2.85 dBTP** | ≤ −1.0 |
| loudness range | 13.30 LU | **5.7 LU** | ≤ 6 |
| max sample | −0.0 dBFS | −2.9 dBFS | headroom |

Method: two-pass `loudnorm` (dynamic, measured values fed back) to −14 LUFS / −2.6 dBTP /
LRA 4.5, then `alimiter` at −3 dB, then AAC-LC 256 kb/s. Measured on the encoded file, not
on the filter graph.

## Shot-card gate — the film against its own cards

70 probes over 23 cards: **43 pass · 10 fail · 17 skip** (75.7 % verified). This is the
film's own specification, written from the engine and then measured against it.

Failing shots, with the numbers:

| shot | what the card promised | what was measured |
|---|---|---|
| S03 | gut lit from inside | endpoint 0.0029 (a 6 % push measures 0.0185) |
| S04 | reaction glows inside the body | endpoint 0.0060 |
| S05 | tank A drains 0.92 → 0.35 | it **fills** 0.62 → 0.92 |
| S07 | mixture glows to 6.0 | peaks at **2.5** |
| S08 | silence ≤ −12 dBFS before ignition | **−6.15 dBFS** (was −3.49 in the shipped mix) |
| S09 | valve slams through 0.94 of a quarter turn | endpoint 0.0007, gap ratio 1.09 — grain, not motion |
| S10 | jet becomes a train | oscillates 0.45–0.70, never extends |
| S20 | machine hero shot | endpoint 0.0056 |
| S21 | beetle walks out 3.2 m | endpoint 0.0053 |
| S22 | leaf wide | endpoint 0.0059, gap ratio 1.59 |

The 17 skips are subject-coverage probes: they need a camera projection of the subject, which
a decoded file cannot provide. Skips are printed, never counted as passes.

## What this means

The picture did not change in this delivery — only the mix was corrected. The ten shot
failures are a production problem, not a mastering problem: six shots sit below the motion
floor, three promises were never animated, one mix hole was never cut. `agents/crew.py` has
already turned that report into a repaired card set and a scene-request list
(`films/plans/wet-leaf-crew-plan.json`); the next render is what closes them.

Reproduce every number here:

```bash
python3 skills/06-compositing-forensic-qa-and-drive/scripts/qa_delivered.py media_tmp/wet-leaf-90s-audit.mp4
python3 scripts/probe_pass.py --cards films/cards/wet-leaf/cards.json \
    --video media_tmp/wet-leaf-90s-audit.mp4 --trace films/cards/wet-leaf/trace.json
```
