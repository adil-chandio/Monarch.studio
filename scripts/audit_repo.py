#!/usr/bin/env python3
"""
Monarch Studio — Repository Self-Audit
======================================
The gate that catches the *class* of bug that silently drops a new session below
benchmark: missing assets, dead doc links, imports that cannot run in a fresh clone,
a gate that stopped biting, forbidden glyphs, hardcoded /tmp dependencies.

Run it in a fresh sandbox right after `scripts/bootstrap_v16_blender.sh`, and in CI
on every PR:

    .venv/bin/python3 scripts/audit_repo.py
    .venv/bin/python3 scripts/audit_repo.py --json

Exit 0 = clean, 1 = something is broken. Prints an actionable fix for each failure.
"""
import argparse
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC_FILES = ["AGENTS.md", "README.md", "CLAUDE.md"]
SKIP_DIRS = {".git", ".venv", "__pycache__", "node_modules", "media", ".cache", "build", "dist"}
PY_ROOTS = ["sdk", "scripts", "projects"]
FORBIDDEN_GLYPHS = {"\u00b5": "MICRO SIGN", "\u03bc": "GREEK MU", "\u2022": "BULLET", "\ufffd": "REPLACEMENT"}
_DEVNULL_PYC = str(Path(tempfile.gettempdir()) / "monarch_audit_compile.pyc")
TMP_ASSET_RE = re.compile(r'["\']/tmp/[^"\']*\.(hdr|exr|jpg|jpeg|png|glb|gltf|ply)["\']')

results = []


def add(name, ok, detail=""):
    results.append({"check": name, "ok": bool(ok), "detail": detail})


def tracked_files(suffix=None):
    try:
        out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True)
        files = [REPO / line for line in out.stdout.splitlines() if line.strip()]
    except Exception:
        files = [p for p in REPO.rglob("*") if p.is_file() and not any(s in p.parts for s in SKIP_DIRS)]
    if suffix:
        files = [f for f in files if f.suffix.lower() in suffix]
    return files


def check_doc_links():
    missing, checked = [], 0
    pattern = re.compile(r"\]\((\./[^)#?]+|\.\./[^)#?]+)")
    for doc in tracked_files({".md"}):
        try:
            text = doc.read_text(errors="ignore")
        except Exception:
            continue
        for m in pattern.finditer(text):
            target = (doc.parent / m.group(1)).resolve()
            checked += 1
            if not target.exists():
                missing.append(f"{doc.relative_to(REPO)} -> {m.group(1)}")
    add("doc links resolve", not missing, "; ".join(missing[:6]) or f"{checked} links checked")


def check_py_compiles():
    bad, count = [], 0
    for root in PY_ROOTS:
        for f in (REPO / root).rglob("*.py"):
            if any(s in f.parts for s in SKIP_DIRS):
                continue
            count += 1
            try:
                py_compile.compile(str(f), doraise=True, cfile=_DEVNULL_PYC)
            except py_compile.PyCompileError as e:
                bad.append(f"{f.relative_to(REPO)}: {str(e).splitlines()[-1][:80]}")
    add("python compiles", not bad, "; ".join(bad[:4]) or f"{count} files")


def check_json():
    bad, count = [], 0
    for f in tracked_files({".json"}):
        count += 1
        try:
            json.loads(f.read_text())
        except Exception as e:
            bad.append(f"{f.relative_to(REPO)}: {e}")
    add("json valid", not bad, "; ".join(bad[:4]) or f"{count} files")


def check_assets():
    sys.path.insert(0, str(REPO / "sdk"))
    try:
        from monarch_blender_v16.asset_paths import report
        rep = report()
        missing = [k for k, v in rep["available"].items() if not v]
        add("vendored assets present", not missing,
            f"missing: {missing} (root {rep['resolved_root']})" if missing else f"root {rep['resolved_root']}")
    except Exception as e:
        add("vendored assets present", False, f"asset_paths import failed: {e}")


def check_tmp_asset_dependency():
    hits = []
    for root in PY_ROOTS:
        for f in (REPO / root).rglob("*.py"):
            if any(s in f.parts for s in SKIP_DIRS):
                continue
            for i, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
                if TMP_ASSET_RE.search(line):
                    hits.append(f"{f.relative_to(REPO)}:{i}")
    add("no /tmp asset dependencies", not hits,
        f"hardcoded /tmp asset paths: {hits[:5]} (commit assets to assets/)" if hits else "clean")


def check_fonts():
    fonts = list((REPO / "sdk" / "monarch_blender_v16" / "fonts").glob("*.ttf"))
    add("compositor fonts present", len(fonts) >= 2, f"{[f.name for f in fonts]}")


def check_glyphs():
    hits = []
    for f in tracked_files({".py"}):
        if any(s in f.parts for s in SKIP_DIRS) or f.name == "audit_repo.py":
            continue
        text = f.read_text(errors="ignore")
        for ch, name in FORBIDDEN_GLYPHS.items():
            if ch in text and "FORBIDDEN" not in text and "FORBIDDEN_TOFU" not in text:
                hits.append(f"{f.relative_to(REPO)} ({name})")
    add("no tofu glyphs in sources", not hits, "; ".join(hits[:4]) or "clean")


def check_skills_indexed():
    skill_dirs = sorted((REPO / "skills").glob("*/SKILL.md"))
    agents = (REPO / "AGENTS.md").read_text(errors="ignore")
    unindexed = [p.parent.name for p in skill_dirs if p.parent.name not in agents]
    add("all skills referenced in AGENTS.md", not unindexed,
        f"not referenced: {unindexed}" if unindexed else f"{len(skill_dirs)} skills")


def check_version_consistency():
    import re as _re
    init = REPO / "sdk" / "monarch_blender_v16" / "__init__.py"
    m = _re.search(r'__version__\s*=\s*"([^"]+)"', init.read_text())
    if not m:
        add("version consistent across docs", False, "__version__ not found")
        return
    ver = m.group(1)
    short = ".".join(ver.split(".")[:2])
    stale = []
    for name in ("README.md", "AGENTS.md"):
        text = (REPO / name).read_text(errors="ignore")
        if ver not in text and short not in text:
            stale.append(name)
    add("version consistent across docs", not stale,
        f"__version__={ver}; docs not mentioning it: {stale}" if stale else f"{ver}")


def check_requirements_pinned():
    import re as _re
    req = REPO / "requirements-v16.txt"
    unpinned = []
    for line in req.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not _re.match(r"^[A-Za-z0-9_.\-]+==[0-9]", line):
            unpinned.append(line)
    add("requirements fully pinned", not unpinned,
        f"unpinned: {unpinned}" if unpinned else f"{sum(1 for l in req.read_text().splitlines() if '==' in l and not l.strip().startswith('#'))} pins")


def check_frame_gate_bites():
    """A sequence with a 3.5 s freeze must be rejected."""
    try:
        from PIL import Image
        import numpy as np
    except Exception as e:
        add("frame gate: static hold fails", False, f"pillow/numpy unavailable: {e}")
        return
    script = REPO / "scripts" / "verify_frames.py"
    with tempfile.TemporaryDirectory() as td:
        rng = np.random.default_rng(0)
        base = rng.integers(0, 255, (96, 54, 3), dtype=np.uint8)
        for i in range(120):
            if i < 15:          # 0.5 s of motion
                arr = np.roll(base, i, axis=1)
            else:               # 3.5 s of frozen frame -> must fail
                arr = base
            Image.fromarray(arr).save(Path(td) / f"f_{i:04d}.png")
        res = run([sys.executable, str(script), td, "--fps", "30"])
        add("frame gate: static hold fails", res.returncode == 1,
            "gate still bites" if res.returncode == 1 else "FRAME GATE IS NOT BITING")


def run(cmd, cwd=REPO, timeout=300):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def check_level_gate_bites():
    script = REPO / "scripts" / "verify_level_gate.py"
    example = REPO / "docs" / "examples" / "example_plan_spider_web.json"
    if not example.exists():
        add("level gate: example passes", False, "example plan missing")
        return
    good = run([sys.executable, str(script), str(example)])
    add("level gate: example passes", good.returncode == 0, (good.stdout or good.stderr).strip().splitlines()[-1][:100])

    lazy = {
        "film": {"title": "Lazy Control", "topic": "anything", "duration_sec": 60, "fps": 30},
        "criteria": {k: {"score": 1, "evidence": "It will be very nice and people will like it a lot."} for k in
                     ["physical_spine", "stakes_anchor", "scale_inversion", "one_image", "reversal", "instrument",
                      "truth_discipline", "sound_identity", "restraint", "loop", "anti_clone", "craft_density"]},
        "one_image": "a nice cinematic shot of the topic",
        "question": {"first_3s": "This is interesting", "answered_at_sec": 5},
        "reversal": {"premise": "it is good", "flip": "it is good", "same_prop": False, "at_pct": 95},
        "claims": [{"text": "x", "tag": "EV0", "source": ""}],
        "sound_palette": {"chosen": ["music"], "banned": [], "silence_at_sec": None},
        "acts": [{"act": "I", "start": 0, "end": 900}],
        "loop": {"first_frame": 0, "last_frame": 0, "object_returned": "x"},
        "anti_clone": {"last_film": "x", "divergence_pct": 10, "differences": []},
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(lazy, fh)
        path = fh.name
    try:
        bad = run([sys.executable, str(script), path])
        add("level gate: lazy plan fails", bad.returncode == 1,
            "gate still bites" if bad.returncode == 1 else "GATE IS NOT BITING — lazy plan passed")
    finally:
        os.unlink(path)


def check_audio_gate_bites():
    script = REPO / "scripts" / "verify_audio_gate.py"
    try:
        import numpy as np
        import soundfile as sf
    except Exception as e:
        add("audio gate: harsh mix fails", False, f"numpy/soundfile unavailable: {e}")
        return
    sr = 48000
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    rng = np.random.default_rng(0)
    harsh = 0.4 * np.sin(2 * np.pi * 4200 * t) + 0.2 * rng.standard_normal(t.size)
    x = np.stack([harsh, harsh], axis=1)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as fh:
        path = fh.name
    sf.write(path, x, sr, subtype="PCM_16")
    try:
        res = run([sys.executable, str(script), path])
        add("audio gate: harsh mix fails", res.returncode == 1,
            "gate still bites" if res.returncode == 1 else "AUDIO GATE IS NOT BITING")
    finally:
        os.unlink(path)


def check_film_validates():
    film = REPO / "films" / "planthopper-gears-v17.json"
    if not film.exists():
        add("reference film.json validates", False, "films/planthopper-gears-v17.json missing")
        return
    res = run([sys.executable, str(REPO / "scripts" / "validate_film.py"), str(film)])
    lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip() and not set(l.strip()) <= {"-", "="}]
    add("reference film.json validates", res.returncode == 0, (lines[-1] if lines else "no output")[:90])


def check_physics_gate_bites():
    script = REPO / "scripts" / "verify_physics_gate.py"
    if not script.exists():
        add("physics gate: catapult in band", False, "verify_physics_gate.py missing")
        return
    res = run([sys.executable, str(script), "--self-test"])
    lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
    add("physics gate: catapult in band", res.returncode == 0, (lines[-1] if lines else "")[:90])


def check_visual_gate_bites():
    script = REPO / "scripts" / "verify_visual_gate.py"
    if not script.exists():
        add("visual gate: self-test", False, "verify_visual_gate.py missing")
        return
    res = run([sys.executable, str(script), "--self-test"])
    ok = res.returncode == 0
    add("visual gate: self-test", ok,
        (res.stdout.strip().splitlines()[-1] if res.stdout else "no output")[:90])


def _gate(path, label, extra=()):
    script = REPO / "scripts" / path
    if not script.exists():
        add(label, False, f"{path} missing")
        return
    res = run([sys.executable, str(script), *extra])
    lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
    add(label, res.returncode == 0, (lines[-1] if lines else "no output")[:90])


def check_ik_gate():
    _gate("verify_ik_gate.py", "ik gate: feet planted", ("--self-test",))


def check_multi_aspect_gate():
    _gate("verify_multi_aspect_gate.py", "aspect gate: subject preserved")


def check_anti_clone_gate():
    _gate("verify_anti_clone.py", "anti-clone gate: metric works", ("--self-test",))


def check_series_gate():
    _gate("verify_series_gate.py", "series gate: season not a playlist", ("--self-test",))


def check_season_valid():
    season = REPO / "films" / "season.json"
    if not season.exists():
        add("season plan valid", False, "films/season.json missing")
        return
    _gate("verify_series_gate.py", "season plan valid", (str(season),))


def check_gpu_parity_gate():
    _gate("verify_gpu_parity.py", "gpu parity: metric works", ("--self-test",))


def check_gpu_readiness():
    _gate("verify_gpu_parity.py", "gpu readiness for reference film",
          ("--film", "films/planthopper-gears-v17.json"))


def check_episode_plan():
    plan = REPO / "films" / "plans" / "trapjaw-latch-plan.json"
    if not plan.exists():
        add("season episode plan is at level", False, "plan missing")
        return
    _gate_path = run([sys.executable, "scripts/verify_level_gate.py", str(plan)])
    lines = [l.strip() for l in (_gate_path.stdout or "").splitlines() if l.strip()]
    add("season episode plan is at level", _gate_path.returncode == 0,
        (lines[-1] if lines else "no output")[:90])


def check_season_film_validates():
    film = REPO / "films" / "trapjaw-latch.json"
    if not film.exists():
        add("season film.json validates", False, "films/trapjaw-latch.json missing")
        return
    res = run([sys.executable, "scripts/validate_film.py", str(film)])
    lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
    verdict = next((l for l in lines if "PASSED" in l or "FAILED" in l),
                   lines[-1] if lines else "no output")
    add("season film.json validates", res.returncode == 0, verdict[:90])


def check_trapjaw_latch_physics():
    script = REPO / "projects" / "trapjaw-latch-pilot" / "trapjaw_physics.py"
    if not script.exists():
        add("trapjaw latch reproduces the strike", False, "trapjaw_physics.py missing")
        return
    res = run([sys.executable, str(script)])
    lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
    verdict = next((l for l in lines if l.startswith("GATE")), lines[-1] if lines else "no output")
    add("trapjaw latch reproduces the strike", res.returncode == 0, verdict[:90])


def check_script_compiler():
    res = run([sys.executable, "scripts/script_to_film.py", "--self-test"])
    add("script compiler blocks what it claims", res.returncode == 0,
        (res.stdout or "").strip().splitlines()[-1] if res.stdout else "no output")
    film = REPO / "projects" / "script-compiler" / "example-vft.mst"
    if film.exists():
        res = run([sys.executable, "scripts/script_to_film.py", str(film)])
        out = (res.stdout or "").strip().splitlines()
        verdict = next((l for l in out if l.startswith("level gate:")), "no gate line")
        add("example .mst compiles to a level plan", res.returncode == 0, verdict[:90])


def check_long_form_plan():
    plan = REPO / "films" / "plans" / "eaten-alive-then-it-fired-from-inside-plan.json"
    film = REPO / "films" / "eaten-alive-then-it-fired-from-inside.json"
    if not plan.exists() or not film.exists():
        add("long-form plan clears the level gate", False, "bombedier plan/film missing")
        return
    res = run([sys.executable, "scripts/verify_level_gate.py", str(plan)])
    line = next((l.strip() for l in (res.stdout or "").splitlines()
                 if l.strip().startswith(("PASSED", "FAILED", "SCORE"))), "no verdict")
    add("long-form plan clears the level gate", res.returncode == 0, line[:90])

    # the act rule must bite in BOTH directions, or it is decoration
    import json as _json
    import subprocess as _sp
    import tempfile as _tf
    data = _json.loads(plan.read_text())
    short = _json.loads(_json.dumps(data))
    short["film"]["duration_sec"] = 60
    short["acts"] = short["acts"][:4]
    with _tf.TemporaryDirectory() as td:
        p = Path(td) / "short.json"
        p.write_text(_json.dumps(short))
        r2 = _sp.run([sys.executable, "scripts/verify_level_gate.py", str(p)],
                     cwd=REPO, capture_output=True, text=True)
    add("act-count law bites both ways", r2.returncode != 0,
        "a 5-act/620s plan relabelled as 60s is rejected" if r2.returncode != 0
        else "a 60s plan with 5 acts was accepted")


def check_pilot_master_frames():
    mp4 = REPO / "media" / "trapjaw-latch-pilot.mp4"
    if not mp4.exists():
        add("season pilot master passes frame gate", False, "pilot mp4 missing")
        return
    res = run([sys.executable, "scripts/verify_frames.py", "--from-mp4", str(mp4)])
    lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
    verdict = next((l for l in lines if l.startswith("PASSED") or l.startswith("FAILED")),
                   lines[-1] if lines else "no output")
    add("season pilot master passes frame gate", res.returncode == 0, verdict[:90])


def check_distribution_gate():
    _gate("verify_distribution.py", "distribution: platform rules bite", ("--self-test",))


def check_distribution_package():
    film = "films/planthopper-gears-v17.json"
    mp4 = "media/planthopper-gears-v17-ultra-full-film.mp4"
    if not (REPO / mp4).exists():
        add("distribution package valid", False, "master mp4 missing")
        return
    _gate("verify_distribution.py", "distribution package valid",
          ("--film", film, "--mp4", mp4, "--out", "dist"))


def check_deliverables_exist():
    out = REPO / "media" / "deliverables"
    thumbs = sorted((out / "thumbnails").glob("*.jpg")) if (out / "thumbnails").is_dir() else []
    ok = len(thumbs) >= 3 and (out / "metadata.md").exists() and (out / "shorts.md").exists() \
        and (out / "manifest.json").exists()
    add("delivery kit present", ok,
        f"{len(thumbs)} thumbnails + metadata/shorts/manifest" if ok
        else "run scripts/make_deliverables.py")


def check_tmp_free_imports():
    """A fresh clone must be able to import the SDK without /tmp state."""
    code = ("import sys; sys.path.insert(0, 'sdk');"
            "import monarch_blender_v16.asset_paths as a;"
            "print(a.assets_root())")
    res = run([sys.executable, "-c", code])
    add("sdk imports from repo root", res.returncode == 0, (res.stdout or res.stderr).strip()[:120])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    checks = [
        check_doc_links, check_py_compiles, check_json, check_assets,
        check_tmp_asset_dependency, check_fonts, check_glyphs, check_skills_indexed,
        check_tmp_free_imports, check_version_consistency, check_requirements_pinned,
        check_level_gate_bites, check_frame_gate_bites, check_audio_gate_bites,
        check_film_validates, check_visual_gate_bites, check_physics_gate_bites,
        check_ik_gate, check_multi_aspect_gate, check_anti_clone_gate,
        check_deliverables_exist, check_series_gate, check_season_valid,
        check_gpu_parity_gate, check_gpu_readiness,
        check_episode_plan, check_season_film_validates, check_trapjaw_latch_physics,
        check_pilot_master_frames, check_script_compiler, check_long_form_plan,
        check_distribution_gate, check_distribution_package,
    ]
    for fn in checks:
        try:
            fn()
        except Exception as e:  # a broken environment is a finding, not a crash
            add(fn.__name__.replace("check_", "").replace("_", " "), False,
                f"check crashed: {type(e).__name__}: {e}")

    failed = [r for r in results if not r["ok"]]
    if args.json:
        print(json.dumps({"passed": not failed, "results": results}, indent=2))
        return 0 if not failed else 1

    print("=" * 74)
    print("MONARCH REPO AUDIT")
    print("=" * 74)
    for r in results:
        print(f"  {'PASS' if r['ok'] else 'FAIL'}  {r['check']:<34} {r['detail'][:70]}")
    print("-" * 74)
    if failed:
        print(f"{len(failed)} CHECK(S) FAILED — fix before trusting a fresh session:")
        for r in failed:
            print(f"  - {r['check']}: {r['detail']}")
        return 1
    print(f"ALL {len(results)} CHECKS PASSED — a fresh clone can reproduce the benchmark.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
