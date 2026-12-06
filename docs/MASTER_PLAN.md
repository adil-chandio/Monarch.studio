# MONARCH MASTER PLAN — `V18.0` → `V19.0`

> **Ek hi document, poora aage ka rasta.** Har phase ka deliverable, acceptance test, aur status. Koi phase "done" tabhi kehta hai jab uska gate green ho.
>
> Rule: **plan → build → gate → document → next chunk.** Bina gate ke kuch bhi "complete" nahi.

---

## 0. Where we stand (measured, `17.5.0`)

| Layer | Status | Evidence |
| :--- | :--- | :--- |
| Film | `76.60s`, `2,298` frames, 4 acts, Mobius loop | delivered master, `sha256 230887e3…` |
| Pipeline | Cycles + OIDN + 3D motion blur, `4.3 s/frame` measured | `PRODUCTION_LEDGER.md` |
| Audio | Velvet ASMR `-14.0 LUFS`, no `3–7 kHz` harshness | audio gate (master + shipped AAC) |
| Typography | clean-screen, `76` cards / `210` words | frame gate + vision audit |
| Level | `24`-point rubric, five killers | level gate (`24/24` vs `11/24` control) |
| Reproducibility | vendored assets, pinned stack, `18` audit checks | fresh-clone audit |
| Physics | latch-spring `418 G`, gear-yaw `3.6° vs 35.8°` | physics gate |
| Resume | `film.json` + gap-only render | proven on a gapped build |

**What is still "animation" rather than simulation:** feet slide on spline paths, one aspect ratio per render, and no automatic clone check between films. That is exactly `P1..P3` below.

---

## Phase map

| Phase | Deliverable | Acceptance test | Status |
| :--- | :--- | :--- | :--- |
| **P0** Baseline hardening | assets, gates, CI, audit | `18/18` green | ✅ `17.5.0` |
| **P1** Leg IK & plant contact | `leg_ik.py` — 2-bone analytic IK, stance-locked feet, swing arcs | `verify_ik_gate.py`: `0.000 mm` drift, `0` violations, `0` inversions; control bug slides `1.193 mm` ✅ | ✅ `18.0.0` |
| **P2** Multi-aspect masters | `multi_aspect.py` + `reframe_masters.py` | aspect exact, subject inside safe area, zero upscale; control aware `100%` vs blind `0%` energy retained ✅ | ✅ `18.0.0` |
| **P3** Anti-clone enforcement | `verify_anti_clone.py` + `films/fingerprints.json` | identical film `0%` (fails), unrelated `81%` (passes); `65%` threshold ✅ | ✅ `18.0.0` |
| **P4** Delivery automation | `make_deliverables.py` + `monarch ship` | 3 thumbnails (frames `435`, `1620`, `2040`), 4 chapters, 3 shorts specs, 6 hashed artifacts ✅ | ✅ `18.0.0` |
| **P5** Series engine | `series.py` + `films/season.json` — shared identity, one escalating axis, motif that mutates and returns | `verify_series_gate.py`: `9/9` negative cases caught; 6-episode season escalates `5.0` orders, siblings diverge `30–53%` ✅ | ✅ `18.1.0` |
| **P6** GPU parity | `render_backend.py` — readiness blockers + SSIM **+ tone + speed** parity | readiness blocked on non-OIDN denoiser; `--real-check` proves 20% light error fails on tone while SSIM passes ✅ · GPU parity itself **unverified** (no GPU here) | ✅ `18.2.0` (harness) |
| **P7** Distribution | `distribution.py` — per-platform metadata, shorts cut commands, 16:9 derive, checksums, thumbnail **provenance** | 4 platforms gated on published limits; provenance separates own frames (`0.833–0.993`) from another film (`0.074–0.288`); `11` self-test cases caught ✅ | ✅ `18.3.0` |

---

## P1 — Leg IK & plant contact (detail)

- **Model:** coxa → femur (`l1`) → tibia (`l2`) analytic two-bone IK, pole vector for the knee plane (a real knee bends forward, never backwards).
- **Stance:** while a foot is planted, its world position is **frozen** for the whole stance (typically `40%` of the cycle). The body moves; the foot does not.
- **Swing:** arc target with a lifted heel, no ground penetration.
- **Gate:** max foot displacement during stance `< 0.05 mm` in scene units; reach `never > l1 + l2`; knee `dot(pole) > 0` on every frame; **negative control** where the target follows the root must fail (slide in centimetres).

## P2 — Multi-aspect (detail)

- Compute a **subject-safe crop window**: keep the subject centroid inside the central `70%` of the frame, prefer the wider horizontal window for `16:9`, the square centre for `1:1`.
- **Never upscale**: a `1080x1920` source cannot produce a `2160x3840` master; the tool must refuse and say so.
- Aspect must be exact (`w/h` within `1e-3`), and every master keeps the deliverable's `fps/duration`.

## P3 — Anti-clone (detail)

Fingerprint components (all derived, none typed by hand): world archetype, dominant palette family, instrument set, sound material palette, average shot length, cut-rate profile, aspect, loop presence, VO line count, cards-per-word. Divergence = weighted distance; **`>= 65%` to ship**.

## P4 — Delivery (detail)

`make_deliverables.py` produces: `thumbnails/thumb_1..3.jpg`, `metadata.md` (title, description, chapters from act boundaries), `shorts.md` (three `30–45s` cutdown specs), `manifest.json` (sha256 of every artifact including the MP4). One command, no manual steps.

---

## Non-negotiables carried through every phase

1. **No claim without a gate.** Every phase ships with a `--self-test` that proves the gate rejects a deliberately broken input.
2. **No `/tmp` dependency for anything a render needs.** Assets vendored, paths resolved.
3. **No silent degradation.** Missing HDRI, missing VO, missing frame → loud failure.
4. **State is derived, never stored.** Disk is truth; `monarch status` reads it.
5. **Documentation is part of the deliverable.** A phase that is built but undocumented counts as unfinished.

## Cadence

`plan → chunk → gate → doc → commit → next chunk`, all inside one session where possible. Each chunk ends with `scripts/audit_repo.py` green, and the version bumped only when a whole phase lands.

---

## P8 — Season in production (episode 2)

| Item | State | Evidence |
|---|---|---|
| Level plan | ✅ | `films/plans/trapjaw-latch-plan.json` — `24/24`, five killers `2/2` |
| `film.json` | ✅ | `films/trapjaw-latch.json` — 14 shots, 1860 frames, validates |
| Latch physics | ✅ | calibrated to `0.1298 ms` / `55.87 m/s` / `85.0 µJ` / `2.84e5 g` |
| Act I pilot render | ✅ | `S01A–S01C`, 360 frames, `540x960`, `spp 6`, `~8.2 s/frame`; master `12.0 s`, frame gate clean |
| Sound identity | ✅ | `build_trapjaw_audio.py` — `-14.4 LUFS`, `-1.5 dBFS` peak, deliberate silence at `7.55 s` |
| Typography | ✅ | `cards.json` — 5 word-synced cards, one emphasis word each |
| Acts II–IV | ⏳ | `1,500` frames remaining (`~3.4 h` on this CPU at `8.2 s/frame`) |
| Publishable upload | ❌ (correctly) | the distribution gate refuses a `12 s` master: long-form `min 33 s`, Shorts `min 15 s` |
| VO + full-length mix | ⏳ | needs `add_voice` lines for a `62 s` cut |
