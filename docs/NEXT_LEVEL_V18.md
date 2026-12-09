# Monarch Studio — The Next Level (`V18` Roadmap)

> **Where we are:** V17.1 ships a `76.60s`, `2,298`-frame, 4-act photoreal Blender film with Velvet ASMR audio, clean-screen kinetic typography, a seamless Mobius loop, and a forensic gate — produced end-to-end in **~4 hours of machine time** by an agent, from a text brief.
>
> **What "next level" means now:** not "more beautiful frames". The frames are already at the ceiling of what a single CPU can path-trace. The next level is **repeatability, agency, and scale**: any new chat should be able to produce a *different* film at this quality without re-deriving the pipeline, and the pipeline should be able to prove it did not regress — numerically, not by vibes.

---

## Tier 1 — `V18.0` "Film Compiler" (highest ROI, ~2–3 sessions)

**Goal:** the pipeline stops being a project folder and becomes a *compiler*: `treatment.json -> film`.

| Item | What it does | Acceptance test |
| :--- | :--- | :--- |
| **1. `film.json` single source of truth** | One schema (acts -> shots -> frame ranges -> scene kind -> shutter/spp -> VO phrase -> camera rig preset -> SFX palette) that *generates* `ACTS2TO4_SPECS`, the VO script, the card timing table, and the audio cue sheet. No duplicated constants across 5 scripts. | Editing `film.json` and re-running produces a consistent registry, card plan, and audio script with zero manual edits. |
| **2. `monarch` CLI** | `monarch plan \| lookdev \| render \| composite \| verify \| ship`. `render` is **resumable**: skips frames that already exist on disk, re-runs only gaps. | Kill a render mid-batch, re-run, and it continues instead of restarting. Total re-work after a crash `< 5` frames. |
| **3. `production_state.json`** | Durable state file (act map, rendered frame ranges, gate results, drive ids, current phase) committed with the project. | A brand-new chat reads one file and resumes a half-finished film with zero questions to the user. |
| **4. Numeric regression gate (visual)** | Perceptual distance (SSIM / cheap LPIPS) between new look-dev stills and `benchmarks/v17.1_full_film_golden/`. Fails if a shot drifts past threshold. | Gate reports a per-shot score; a deliberately broken shot (wrong f-stop) is auto-flagged without a human looking. |
| **5. Numeric regression gate (audio)** | Automate what we measured by hand: `3–7 kHz` vs `42–1,150 Hz` ratio, LUFS, true peak, VO drift, mono fold-down, and a "no energy above `8.5 kHz`" check. | `scripts/verify_audio_gate.py` prints `passed: true` on the current master and fails on a deliberately brightened mix. |
| **6. CI job** | GitHub Action: bootstrap, render a `12`-frame smoke test at `270x480`, run both gates, run SDK unit tests. | PR turns red if a commit breaks the pipeline, in under `6` minutes. |

### Tier 1 progress (updated)

| Item | Status |
| :--- | :--- |
| `film.json` single source of truth | ✅ shipped `17.4.0` (`films/planthopper-gears-v17.json`, `validate_film.py`) |
| Resumable render | ✅ shipped `17.4.0` (`monarch render --execute`; state is *derived from disk*, so no stale state file can lie) |
| Numeric visual gate (SSIM) | ✅ shipped `17.4.0` (`verify_visual_gate.py`, self-test included) |
| Numeric audio gate | ✅ shipped `17.1.0` (+ `--from-mp4`) |
| CI | ✅ shipped `17.3.0` (17 audit checks, all gates forced to fail) |
| `production_state.json` | ✅ superseded — the disk **is** the state; `monarch status` derives it |

> **Already shipped ahead of schedule:** the *idea-level* gate — `docs/CREATIVE_ENGINE.md`, `docs/LEVEL_RUBRIC.md`, `scripts/verify_level_gate.py` — landed in V17.2. So "level for any topic" is now scored before render, not hoped for.

**Why Tier 1 first:** items 4–6 convert "never regress" from a promise into a *build failure*. That is the single biggest quality insurance available.

---

## Tier 2 — `V18.5` "Physical Truth & Multi-Format" (~4–6 sessions)

| Item | What it does | Acceptance test |
| :--- | :--- | :--- |
| **1. Real latch-spring biomechanics** | Replace hand-authored catapult curves with an actual latch + spring + damping simulation (`k`, `c`, preload, latch release) matching the planthopper literature's `~400 G` / `~30 µs` numbers, solved in `biomech_physics.py`. | Simulated peak acceleration and mesh-engagement time land within the published ranges; curves are derived, not keyframed. |
| **2. Proper leg IK** | Two-bone + foot-contact IK so the nymph's legs *plant* on leaf geometry instead of sliding through spline curves. | Zero foot-slide across a `120`-frame walk/plant; contact points stay on the leaf surface within `0.05 mm`. |
| **3. One render, many masters** | Render once at `1080x1920`, then derive `16:9`, `1:1`, and `4K` masters by re-framing the camera (`shift_x/shift_y`) rather than cropping pixels. | All four aspect masters pass the gate and show no re-framing artifacts. |
| **4. Anti-clone fingerprint enforcement** | Wire the existing `tools/director-producer-os/validators/anti_clone_validator.py` + `catalog/production_fingerprints.json` into the render pipeline so a second film cannot reuse the same lens ladder / cut rhythm / color script. | Producing two films in a row yields a validator `pass` with *different* fingerprints (and a `fail` if you copy-paste a shot list). |
| **5. Deterministic SFX asset cache** | Bake each procedural Foley recipe to a hashed `.wav` once, reuse across builds. | Second film's audio build runs in `< 20s` with byte-identical SFX stems. |
| **6. Adaptive score** | The D-Dorian pad's register, brightness, and density follow the tension curve of the shot list (computed, not hand-set per shot). | Score audibly tightens through Act III and releases at the loop, without per-shot manual mixing. |

---

## Tier 3 — `V19` "Studio" (~longer horizon)

| Item | What it does |
| :--- | :--- |
| **1. Library of worlds** | 3–5 reusable *environments* (macro leaf, lab bench, horology bench, museum optics, botanical garden) as parameterized scene modules, so a new subject drops into a proven world in one config. |
| **2. Series engine** | One season = N films sharing a visual grammar, auto-generated from a `season.json` with per-episode anti-clone constraints and a shared audio identity. |
| **3. Delivery automation** | Auto thumbnail (3 candidates from the strongest frames), title/description/chapter metadata, Shorts cutdowns, and Drive folder scaffolding per episode. |
| **4. Human-review console** | A tiny static page (separate from `index.html`) that plays any two versions side-by-side with the gate scores attached, for fast A/B approval. |
| **5. GPU escape hatch** | Optional CUDA/OptiX path that keeps identical outputs at `10–20x` speed, gated behind the same deterministic scenes so results are comparable. |

---

## The one metric that matters

> **"Time from a one-line brief to an approved, gate-passing, publicly hosted master."**

| Version | Measured / target |
| :--- | :--- |
| V16 | `~7 h` (pilot only, hand-rolled) |
| V17.1 (now) | `~4 h` for `76.60s` full film, `~1.5 h` for a `18.4s` pilot |
| V18.0 target | `~2.5 h` full film, `~40 min` pilot (resumable, no re-derivation) |
| V18.5 target | `~2 h` full film + all aspect masters |
| V19 target | `~1 h` per episode, series-consistent |

Everything in Tier 1 is measured against that number, because speed here is not vanity — it is how many films we can actually make.
