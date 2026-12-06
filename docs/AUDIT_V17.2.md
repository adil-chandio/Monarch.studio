# Reproducibility Audit — `V17.2`

> **The question:** what still stops a brand-new chat, in a fresh sandbox, from producing a V17.1-level result on *any* topic?
>
> **How this was answered:** not by opinion. Every claim below was tested in the repo: files inspected, scripts executed, failures forced on purpose. `scripts/audit_repo.py` now re-runs the whole surface in `~1.4 s`.

---

## 1. Verdict

| Question | Answer before this audit | Answer now |
| :--- | :--- | :--- |
| Can a fresh chat *execute* the pipeline? | **Partly — silently degraded** | **Yes** (`12/12` audit checks green) |
| Can it reproduce the reference **look** (lighting, materials)? | **No** — HDRIs/textures were only in `/tmp` | **Yes** — vendored in `assets/` (`7.3 MB`) |
| Can it rebuild the reference **audio master**? | **No** — VO stems sat in `.cache/` (untracked, snapshot-excluded) | **Yes** — rebuilt in `7 s`, identical numbers |
| Does it know the *level* is required, not optional? | No | Yes (`docs/CREATIVE_ENGINE.md` + `verify_level_gate.py`) |
| Does it catch its own regressions? | No | Yes (`audit_repo.py` + CI workflow) |
| Will the *idea* be as good? | Luck | **Gated** (`>= 22/24`, five killers) |

**Bottom line:** the *execution floor* is now reproducible from the repository alone. The *idea ceiling* is gated, not guaranteed — that is the honest split, and §3 keeps it explicit.

---

## 2. Flaws found and fixed

| # | Flaw (verified) | Why it silently dropped the level | Fix shipped |
| :--- | :--- | :--- | :--- |
| 1 | `ASSET_DIR = "/tmp/v16_assets"` in all three engines; `0` HDRI/texture files tracked | Fresh `/tmp` → `setup_hdri_ibl` fell back to a **flat grey world**. Renders would look cheap with no error at all | `assets/hdr` + `assets/tex` vendored (`7.3 MB`), resolved by new `sdk/monarch_blender_v16/asset_paths.py` |
| 2 | `setup_hdri_ibl` passed silently when the file was missing | The most expensive kind of bug: beautiful code, wrong light, no signal | Default is now `allow_missing=False` → raises with the searched roots and the fix |
| 3 | VO stems (`vo_01..09.wav`, `7 MB`) lived in `.cache/planthopper_v15/vo` — gitignored **and** excluded from workspace snapshots | The reference audio master could not be rebuilt, so the "audio benchmark" was unreproducible | Vendored to `assets/vo/v17/`; `VO_DIR` now prefers the repo |
| 4 | No self-audit — nothing checked that docs, assets, imports, and gates still lined up | A single refactor could break a fresh clone and nobody would know until the next session failed | `scripts/audit_repo.py` — `12` checks incl. **forcing both gates to fail** |
| 5 | No CI | Regressions were only discoverable by burning a session | `.github/workflows/quality-gates.yml` |
| 6 | `tools/director-producer-os/` (creative OS, `22` files) was gitignored | A new chat could not see the dramaturgy/anti-clone layer at all | Tracked and referenced from `AGENTS.md` |
| 7 | "Level" existed only as taste | Nothing forced an idea to be at level before `4 h` of render | `docs/CREATIVE_ENGINE.md`, `docs/LEVEL_RUBRIC.md`, `scripts/verify_level_gate.py` |

### Proof that the audio path is truly fixed

The reference master was rebuilt **from repository assets only**, in a fresh process:

```
[VO Lock] Assembled 9 studio-dry lines across 76.60s (max duration drift: 0.05 ms)
integrated_lufs: -14.0   true_peak_db: -1.01
sfx_warmth_over_harshness_db: 63.5   duration_sec: 76.6
```

Identical to the delivered master. Before the fix, that command would have failed on a missing VO directory — or worse, produced a master with the wrong narration.

### Current audit output

```
PASS  doc links resolve                  18 links checked
PASS  python compiles                    26 files
PASS  json valid                         10 files
PASS  vendored assets present            root /home/user/Monarch.studio/assets
PASS  no /tmp asset dependencies         clean
PASS  compositor fonts present           ['Montserrat-VF.ttf', 'JetBrainsMono-VF.ttf']
PASS  no tofu glyphs in sources          clean
PASS  all skills referenced in AGENTS.md 9 skills
PASS  sdk imports from repo root         /home/user/Monarch.studio/assets
PASS  level gate: example passes         PASSED — plan is at level
PASS  level gate: lazy plan fails        gate still bites
PASS  audio gate: harsh mix fails        gate still bites
ALL 12 CHECKS PASSED — a fresh clone can reproduce the benchmark.
```

---

## 3. What is still **not** reproducible (open, with mitigation)

| # | Gap | Severity | Why it exists | Mitigation in place | Real fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| A | **Render time** — `~3.5 h` for `2,298` frames on this CPU | Medium (cost, not quality) | No GPU; Cycles is CPU-bound here | Pilot-first gate; batch sizing in `PRODUCTION_LEDGER.md` | `V19` optional GPU path (`10–20x`) |
| B | **Rendered frames** are not stored | Medium | `2.3 GB` of PNG/JPG; `/tmp` is ephemeral by design | Deterministic engines + registry regenerate them exactly | Cache finished masters on Drive (already done) |
| C | **Mid-render resume** | Medium | No `production_state.json`; a crash loses the current batch | Batches bounded to `~20–25 min` | `V18` Tier 1 `monarch render --resume` |
| D | **Voice timbre for a NEW script** | Low–Medium | `add_voice` audition is per-session; the chosen voice cannot be serialized into the repo | Same voice reused within a session; register **once** and reuse the `voice_id` for all lines | Narrative voice profile documented per series |
| E | **Bit-identical pixels** | Low | OIDN / bpy patch versions produce micro-differences | Pinned `bpy==4.5.17`, `numpy==1.26.4`, `scipy==1.17.1`; equality is perceptual, not binary | Golden-frame SSIM gate (`V18` Tier 1) |
| F | **Reference-film GLB props** (`20 MB`, Act I only) | Low | Deliberately not vendored to keep clones light | New topics build hero props procedurally; `assets/README.md` documents the download | Vendor on demand |
| G | **The idea itself** | **Highest** | A rubric can demand a reversal, an instrument, and one unseen image; it cannot invent one for you | Plan gate rejects generic output (`11/24` control), forces the six ladders and the `65–85%` reversal | Human line in the brief: *"one visual idea I have not seen"* |
| H | **No numeric visual regression gate** | Medium | Look-dev approval is still a vision review, not a score | `12` golden stills + manifest + explicit `regression_contract` | SSIM/LPIPS gate (`V18` Tier 1) |
| I | **Audio "clean-screen" check is manual** | Low | The visual clean-screen rule is enforced by inspection, not detection | Written as a hard rule in `AGENTS.md` §1.3 + golden frames | Overlay detector (`V18`) |

**Honest summary of severity:** G is the only gap that can make a new chat produce a *worse film* while passing every automated check. A, B, C, H cost time or review effort, not quality. D and E are small, permanent, and documented.

---

## 4. How to use this in a new chat

```text
1. bash scripts/bootstrap_v16_blender.sh
2. .venv/bin/python3 scripts/audit_repo.py        # must be 12/12 green
3. .venv/bin/python3 scripts/verify_level_gate.py plan.json   # must be >= 22/24
4. skills/01 .. 09 -> render -> verify_v16_gate.py -> verify_audio_gate.py -> Drive
```

If step `2` fails, **stop** — the repo is telling you the pipeline is degraded, and rendering anyway is how a session silently produces a below-benchmark film.
