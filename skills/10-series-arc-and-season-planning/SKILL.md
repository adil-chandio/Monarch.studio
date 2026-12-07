---
name: 10-series-arc-and-season-planning
description: Series arc and season planning: one bench, one lens, one ear, one quantity that grows each episode. Use when starting episode 2 or later.
metadata:
  status: prose-only
---

# Stage 10 — Series Arc & Season Planning (`SKILL.md`)

> **Benchmark Standard:** A season is not the same film six times. It is one bench, one lens,
> one ear — and a single quantity that grows every episode until it costs something the
> previous episode never had to pay. This playbook makes that enforceable **before** any
> render time is spent.

---

## 1. When to run this stage

- Any time more than one film is planned around a subject family ("insects that use gears",
  "machines smaller than a fingernail", a returning series, a channel).
- **Before** writing the second episode's plan. Planning ep2 without the season file is how
  a channel becomes a template.

---

## 2. The season file (`films/season.json`)

```
series.identity   world / palette / instruments / sound_materials / aspect / motif   <- the glue
escalation.name   the ONE measurable quantity that grows                            <- the spine
escalation.min_step   how much it must grow per episode (orders of magnitude)
episodes[].stakes.<name>   the numeric value for that episode
episodes[].stakes.new_cost what the new scale costs (>= 25 chars, unique per episode)
episodes[].one_image       the single describable frame, unique per episode
episodes[].motif           mutates each episode, MUST return in the finale
episodes[].rhythm          mean_shot_s / shot_sd_s / shutter / spp / cards_per_word / vo_lines
episodes[].palette_add     one accent colour this episode owns
```

Start from the scaffold:

```bash
.venv/bin/python3 scripts/verify_series_gate.py --template > films/season.json
```

---

## 3. The five rules the gate enforces

| # | Rule | What failure looks like | Gate message |
|---|------|------------------------|--------------|
| 1 | **Identity kept** | ep3 drifts into a different world/lens | `world ... != series world ... that is a different series` |
| 2 | **Escalation real** | ep4 has the same stakes as ep3 | `escalates 0.0 orders ... the season stands still` |
| 2b | **Escalation is never free** | every episode says "it's bigger now" | `episodes [1,2,3] pay the same price` |
| 3 | **No repeated film** | ep2 is ep1 with a different insect | `ep1 and ep2 are the same image (100% word overlap)` |
| 4 | **Motif mutates, then returns** | six unrelated visual ideas | `finale motif does not call back to ep1` |
| 5 | **Siblings diverge** | ep3 is a re-skin of ep2 | `ep3 is a re-skin of ep2 (0% < 25%)` |

Thresholds live at the top of `sdk/monarch_blender_v16/series.py`:
`MAX_ONE_IMAGE_OVERLAP 0.45`, `MIN_MOTIF_GAP 0.40`, `MIN_CALLBACK_OVERLAP 0.30`,
`MIN_SIBLING_DIVERGENCE 0.25` (siblings share a world, so this is deliberately lower than
the `0.65` a foreign film must clear).

---

## 4. How the numbers are obtained (no vibes)

- **Divergence** reuses `scripts/verify_anti_clone.py::divergence` — one definition of
  "different film" in the whole repo.
- **Realised episodes** (with a `film` path that exists) are fingerprinted from the actual
  shot registry. **Planned episodes** are fingerprinted from their declared `rhythm`;
  the gate prints a warning saying the divergence is declared, not measured. That warning
  is honest, not decoration — it disappears as episodes ship.
- **Escalation** is arithmetic on `stakes.<axis>`, not adjectives. If a beat cannot be
  given a number, the axis is wrong.

---

## 5. Production cadence

```bash
.venv/bin/python3 scripts/monarch.py season films/season.json   # gate + build queue
```

Output ends with `next to build: ep2 '...'`. Build **that** episode — not the one that
looks most fun. When it ships, set `"realised": true`, point `"film"` at the new
`film.json`, register it with `scripts/verify_anti_clone.py --register`, and re-run the
season gate.

**Rule:** the season gate is red or green, never "mostly fine". A red season with one shot
episode is a better state than six rendered episodes that repeat each other.

---

## 6. Honest limits

- Divergence on a *planned* episode is declared by its author, so it can be gamed by lying
  in `rhythm`. The mitigation is order of operations: rhythm is the thing you render from,
  so a lie there produces a film that does not match its own spec — and the realised
  fingerprint replaces the declared one the moment the film exists.
- `one_image` distinctness is a word-overlap proxy. Two genuinely different images can share
  vocabulary; the `0.45` ceiling is loose enough for that and tight enough to catch a copy.
