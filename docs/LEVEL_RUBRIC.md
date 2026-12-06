# The Monarch Level Rubric — `24` Points, Topic-Agnostic

> **Purpose:** "same level for any topic" needs a definition that does not depend on the subject. This is it. Score the *plan*, not the render. A film that scores `24/24` but renders badly is a pipeline bug; a film that scores `16/24` and renders beautifully is a beautiful waste of `4 hours`.
>
> Enforced by `scripts/verify_level_gate.py`. **Pass = `>= 22/24`, zero failing killer criteria, and every structural field present.**

---

## The 12 criteria (0 / 1 / 2 each)

Killers marked **K** — a `0` or `1` on any killer is an automatic fail regardless of total.

| # | Criterion | `0` | `1` | `2` |
| :--- | :--- | :--- | :--- | :--- |
| 1 **K** | **Physical spine** | "It is amazing" / theme words only | A mechanism is named but nothing follows from it | A named law/quantity *decides the turns*: the story's reversal is a consequence of the physics |
| 2 **K** | **Stakes anchor** | Why the subject is interesting to specialists | Interesting, but the viewer is a spectator | The viewer's own world (body, money, safety, time) is at stake in the first `10s` |
| 3 | **Scale inversion** | No contrast | Big/small mentioned | A measurement that makes the subject absurd in its own units (`per body-length`, `per gram`, `per heartbeat`) |
| 4 **K** | **The one image** | Generic ("beautiful macro shot") | A good shot, but a shot we have all seen | A specific, filmable frame that the audience has never seen, describable in one sentence with nouns and a verb |
| 5 | **Reversal** | No turn | A new fact introduced late | The assumption formed in Act I is *visibly disproven by the same prop*, at `65–85%` of runtime |
| 6 | **Instrument** | "Scientists found" | A generic tool is mentioned | A specific instrument with a year/material/flaw, and it **changes the answer** on screen |
| 7 **K** | **Truth discipline** | No evidence tags | Tags exist but the `EV0` spine is missing | Every claim tagged `EV0/EV1/EV2`; all `EV0` claims sourced; no `EV2` claim spoken as fact |
| 8 **K** | **Sound identity** | Stock epic bed | Diegetic foley, but default palettes | A material palette implied by the physics (not the genre), at least one **banned** palette, and one deliberate silence at the peak |
| 9 | **Restraint** | HUD boxes / panels / labels over the frame | Some clutter | Zero overlays beyond word-synced type; the image is allowed to be quiet |
| 10 | **Loop** | No return | Same location, different idea | Last frame is the first frame **one idea heavier**: same object, same lens, changed meaning |
| 11 | **Anti-clone** | Would describe the previous film with the nouns swapped | `35–64%` divergence | `>= 65%` divergence across world, palette, instrument, sound, rhythm |
| 12 | **Craft density** | `> 3.0 s` holds, static camera, cut-on-beat only | Mixed | No hold past `3.0 s`, first frame in motion, average shot `1.7–2.4 s`, camera is a narrator |

---

## Structural requirements (separate from the score)

| Field | Requirement |
| :--- | :--- |
| `acts` | `4` up to `120 s`, `5` beyond it, contiguous from frame `0`, last frame == `round(duration_sec * fps) - 1` |
| `question.first_3s` | Must exist; the unanswered question posed before any explanation |
| `question.answered_at_sec` | Must be inside the final `25%` of runtime |
| `reversal.same_prop` | Must be `true` |
| `reversal.at_pct` | `65–85` |
| `claims` | `>= 3` with tag `EV0`, each with a real source; no `EV0` claim may be unsourced |
| `sound_palette.chosen` | `>= 2` materials; `sound_palette.banned` `>= 1` (a rejected default) |
| `loop.first_frame` / `loop.last_frame` | `0` and the final frame index |
| `anti_clone.divergence_pct` | `>= 65` |

---

## What a fail looks like in practice

| Symptom | Score | Why it fails |
| :--- | :--- | :--- |
| "Epic cinematic video about spider webs, stunning visuals, 4K" | `6/24` | No spine, no image, no reversal, no stakes — this is the default output of a model that did not read the repo |
| "Explainer with labelled diagrams of silk proteins" | `13/24` | Mechanism present, but no stakes, no reversal, HUD clutter (killer #9-adjacent), instrument = "scientists" |
| A gorgeous `60s` macro of a web in rain, no words | `11/24` | Beautiful, no question, no answer, no rewatch reason |
| The V17.1 planthopper film | `24/24` | Every criterion evidenced |

---

## Why score the plan and not the pixels?

Pixels are already gated (`scripts/verify_v16_gate.py`, `scripts/verify_audio_gate.py`, the golden set). Pixels cannot tell you whether the *idea* was at level. If the plan scores `24` and the render passes, the film is at level — for **any** topic, by construction rather than by luck.

**That is the answer to "same level in a new chat":** the new chat is not asked to be as good as this session. It is required to *prove* it, with a plan, before it is allowed to spend four hours of render time.

### Why the act count scales

A 30-90 s short carries four acts: hook, mechanism, reversal, loop. Past two minutes the
same spine forces every act past 30 s and the middle sags, so the law becomes five acts
(`docs/SCRIPT_FORMAT.md` compiles both shapes, and `scripts/script_to_film.py` blocks a
script whose act count does not match its runtime). The exception is bounded at
`LONG_FORM_SEC = 120` and checked in `verify_level_gate.py`; it is not a free choice.
