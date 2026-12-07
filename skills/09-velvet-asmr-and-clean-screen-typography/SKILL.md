---
name: 09-velvet-asmr-and-clean-screen-typography
description: Velvet ASMR mix and clean-screen kinetic typography: the sound never hurts, the frame is never cluttered. Use before delivery, when retention or legibility is in doubt.
metadata:
  status: prose-only
---

# Stage 09 — Velvet ASMR Audio & Clean-Screen Kinetic Typography (`SKILL.md`)

> **Mission:** the two things that decide whether a viewer watches to the end: **the sound never hurts**, and **the frame is never cluttered**. Everything else is cinematography; these two are retention physics.

**Reference implementation:**
- `sdk/monarch_blender_v16/eargasm_sfx_engine.py` — `master_broadcast_mix`, warmth/harshness balance, binaural Haas ITD, D-Dorian warm pad.
- `sdk/monarch_blender_v16/retention_compositor.py` — `build_viral_kinetic_cards`, `composite_viral_kinetic_captions`.
- `projects/planthopper-gears-v17-ultra-pilot/build_v17_full_asmr_audio.py` — full `76.60s` master builder.
- Delivered proof: `-14.0 LUFS`, `-1.01 dBTP`, `0.05 ms` max VO drift, `+63.5 dB` warmth-over-harshness.

---

## PART A — Velvet ASMR Sound Design

### 1. The No-Pain Law (hard ban)

1. **Never** let a metallic/synthetic transient concentrate energy in **`3–7 kHz`**. That band is the ear-canal resonance zone: it reads as "piercing", causes fatigue within `20–30 s`, and is the #1 reason macro/gear ASMR videos get skipped.
2. Implementation that works: a **bell-shaped notch** on every metallic click layer (`-6.5 dB @ 3.3 kHz`, `-5.5 dB @ 5.4 kHz`, `Q ≈ 0.9`) plus a master **low-pass at `7.8 kHz`** and a `shelf` of `-2 dB` above `6 kHz` on the SFX bus only (never on the VO).
3. **Verify it numerically, not by ear alone — two metrics, two thresholds:**
   - **SFX bus** (`60–850 Hz` body vs `2,500–6,000 Hz` pain zone, measured *before* the VO/pad): gate `>= +30 dB`. V17.1 measured **`+63.5 dB`**.
   - **Final master** (`42–1,150 Hz` vs `3–7 kHz`, measured on the mixed master): gate `>= +14 dB`, because VoiceOver intelligibility legitimately lives at 2–5 kHz. V17.1 measured **`+20.6 dB`**; the V17.0 pilot measured `+11.5 dB` and fails the current floor.
   - **Never compare the two numbers** — judging a VO master by the SFX-bus figure makes a healthy mix look broken, and judging the SFX bus by the master figure lets harshness through.
   - Run `scripts/verify_audio_gate.py <file> --profile master|sfx`. It also checks true peak (4x oversampled), NaN/clipping/DC, mono fold-down, `> 8.5 kHz` leakage, and edge silence.

### 2. Replace metal with warm wood/silk/water/sub

| Instead of | Use | Recipe |
| :--- | :--- | :--- |
| `4.4 kHz + 11.7 kHz` gear tick | **rosewood marimba click** | `420–1,150 Hz` pitched body, `~6 ms` attack, `~90 ms` decay, `±7%` humanized |
| sharp ratchet snap | **walnut ratchet lock** | `180–620 Hz` filtered noise burst + low thock |
| friction screech | **silk-leather friction pad** | band-limited noise `300–1,600 Hz`, slow `~280 ms` envelope, no resonance |
| glassy droplet | **water bloop droplet** | sine sweep `900 -> 380 Hz` in `45 ms`, tiny reverb tail |
| sub-bass "boom" | **deep `44 Hz` heartbeat** | `44 Hz` sine + `2nd` harmonic at `-14 dB`, `~320 ms` decay |
| dramatic score | **hypnotic D-Dorian warm pad** | 3 detuned saw/sine voices, `LPF 1.1 kHz`, slow LFO, `-22 dB` under VO |

### 3. Binaural Space Without Fatigue

1. **Haas ITD panning:** pan moving objects with `0.4–0.9 ms` inter-aural delay plus `1.5–3 dB` level difference. Do **not** use hard `L/R` ping-pong, which startles the ear.
2. **Mono-compatible check:** sum to mono and confirm nothing cancels below `-6 dB`. Phone speakers are mono.
3. **Sub-vacuum before impacts:** duck the ambient bed `-18 dB` for `180–280 ms` immediately before a launch/failure. The contrast is what creates the goosebump; the transient itself must **not** get louder to compensate.

### 4. VoiceOver Lock & Master Chain

1. **Sub-millisecond phrase alignment:** cross-correlate each dry VO phrase against the reference (`48 kHz`, float64). Gate: `max drift <= 1.0 ms` (V17.1: `0.05 ms`). Never hand-place VO on a timeline.
2. **Sidechain ducking:** `-3.2 dB` on SFX, `-5.5 dB` on the pad while speech is present. Voice is unprocessed apart from presence EQ and a `2.5:1` compressor at `-18 dB` threshold.
3. **Encoder headroom (measured):** the WAV at `-0.99 dBTP` shipped as AAC at **exactly `-1.00 dBTP`**. Master to **`-1.5 dBTP`** so lossy codecs land at or below `-1.0`. Always verify the shipped file: `verify_audio_gate.py --from-mp4 film.mp4`.
4. **Master chain order:** bus sum -> gentle tape saturation (`tanh`, drive `1.15`) -> `pedalboard` `BrickwallLimiter(ceiling_db=-1.0, release_ms=65, lookahead_ms=5, true_peak=True)` -> `pyloudnorm` to `-14.0 LUFS`.
4. **NEVER use `pedalboard.Limiter`** — its makeup gain pushes integrated loudness above `-14 LUFS`. Only `BrickwallLimiter`.
5. **Clamp before sqrt:** `np.maximum(0.0, uniform_filter1d(x*x))` before `np.sqrt` — otherwise negative ringing produces NaN in the float WAV.

---

## PART B — Clean-Screen Karaoke-Spring Kinetic Typography

### 1. The Clean-Screen Law

1. **Zero HUD boxes. Zero subtitle pills. Zero telemetry panels over the 3D frame.** The Cycles render is the product; any opaque rectangle is a tax on perceived production value.
2. Bars, rules, gradients, and glows are allowed **only** where they sit under/behind a word they belong to — never as a full-width container.
3. If you feel the shot needs a label, the shot is not communicating. Fix the shot.

### 2. Card Construction (what actually ships)

1. **Word-synced micro-cards, not sentence blocks.** V17.1 shipped **`76` cards across `210` narrated words** — roughly `2.8` words per card. A card lives exactly as long as its words are spoken (`+ 2–3` frames of tail).
2. **Three-tier type scale:** `122 px` climax word, `78 px` power word, `64 px` body, all in `Montserrat-VF` (variable weight axis per tier).
3. **Grade stack per card:** two-stop vertical gradient fill -> colored optical glow (gold `#F2C46B`, cyan `#59E3D3`, coral `#FF6B5A`) -> `5 px` obsidian contour stroke -> glowing underline bar sized to the word.
4. **Karaoke-Spring ignition:** the active card pops in over `5–7` frames with a critically-damped spring (`zeta ≈ 0.72`), scale `0.94 -> 1.00`, opacity `0 -> 1`, plus a `1.5 px` blur-to-sharp sweep. No bounce past `1.02` — overshoot reads as amateur.
5. **Placement:** centered in the lower-third safe band, `~78%` frame height for portrait `1080x1920`, never over a hero detail. Track the frame content; shift the card left/right when the subject occupies center.

### 3. Glyph Safety (Tofu guard)

- ASCII only: `um` (never `µ`/`μ`), `|` or `//` (never `•`). `scripts/verify_v16_gate.py` scans compositor scripts for these codepoints and **fails the build** — treat a hit as a production bug, not a warning.
- Test every shipped font file for the exact card strings before rendering `2,298` frames.

---

## PART C — Verification Checklist

- [ ] `3–7 kHz` notch + `7.8 kHz` master LPF present and measurable on the master.
- [ ] `scripts/verify_audio_gate.py <master> --profile master` -> `passed: true` (warmth-over-harsh `>= +14 dB`; V17.1: `+20.6 dB`).
- [ ] `scripts/verify_audio_gate.py <sfx_bus> --profile sfx` -> `passed: true` (warmth-over-harsh `>= +30 dB`; V17.1: `+63.5 dB`).
- [ ] `max_vo_drift <= 1.0 ms` (V17.1: `0.05 ms`).
- [ ] `-14.0 LUFS` ± `0.5`, true peak `<= -1.0 dBTP`, no NaN / clipping in the float WAV.
- [ ] Mono fold-down check passes.
- [ ] Zero HUD boxes / subtitle pills in `6` sampled master frames.
- [ ] Card count == word count coverage (every narrated word appears in exactly one card window).
- [ ] No forbidden glyphs in compositor source (gate `passed: true`).
- [ ] Loop boundary frame carries a card that resolves cleanly into the first card of frame `0`.
