# Vendored Assets

> **Law: nothing a render depends on may live in `/tmp`.** `/tmp` is wiped between sessions, and the old engines pointed `ASSET_DIR` at `/tmp/v16_assets`. A wiped `/tmp` did not crash the render — it silently swapped the HDRI for a flat grey world, which is the exact "lighting looks cheap and nobody can say why" failure. Assets now live here, tracked in git, resolved by `sdk/monarch_blender_v16/asset_paths.py`.

## What is here

| Path | Contents | Size | Source / licence |
| :--- | :--- | :--- | :--- |
| `hdr/` | `spruit_sunrise_1k`, `ferndale_studio_04_1k`, `quarry_01_1k` (32-bit `.hdr`, `1k`) | 4.4 MB | Poly Haven — **CC0**, no attribution required |
| `tex/` | `brick_*`, `hardwood2_*`, `waternormals` (diffuse / bump / roughness) | 3.0 MB | Poly Haven — **CC0** |
| `vo/v17/` | `vo_01..vo_09.wav` — the locked studio-dry narration stems for the V17 film | 7.0 MB | Generated with the session voice lock; kept so the reference master stays rebuildable |

Total: **14.3 MB**. Small enough to track, large enough that losing it costs a whole session.

## Resolution order (implemented in `asset_paths.py`)

1. `$MONARCH_ASSETS` — explicit override (shared read-only mount, CI cache)
2. `<repo>/assets` — the normal case
3. `/tmp/v16_assets` — legacy cache, still works if present

`require_asset(rel)` raises with the searched paths and the fix instead of silently degrading. `setup_hdri_ibl(..., allow_missing=False)` is now loud by default.

## Adding an asset

1. Put it in the right folder (`hdr/`, `tex/`, `vo/<project>/`, `glb/`).
2. Keep it CC0 or self-generated — no paid/licensed material in this repo.
3. `git add` it and commit; do **not** add a `.gitignore` rule for it.
4. Run `.venv/bin/python3 scripts/audit_repo.py` — "no /tmp asset dependencies" and "vendored assets present" must stay green.

## Deliberately not vendored

`glb/` reference props (`CarbonFrameBike_clean`, `ChronographWatch`, `DiffuseTransmissionPlant`) are `20 MB` of Poly Haven CC0 models used only by the Act I pilot. They are not needed for new topics (hero props are built procedurally by `build_full_film_meshes_v17.py`), so they stay out of git to keep clones light. If you need to re-render Act I exactly, download them from Poly Haven into `assets/glb/` — the engines will pick them up automatically.
