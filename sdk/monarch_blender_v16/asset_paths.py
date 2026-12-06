"""
Asset resolution for Monarch Studio — never let a missing HDRI pass silently.

Why this module exists
----------------------
The V16/V17 engines used to hardcode `ASSET_DIR = "/tmp/v16_assets"`. Every fresh
sandbox has an empty `/tmp`, so a new session would render with `setup_hdri_ibl`
silently falling back to a flat grey world — the exact "lighting looks cheap and
nobody knows why" failure. The HDRIs and tiling textures are now vendored in
`assets/` (Poly Haven, CC0), and this module resolves them in a fixed order while
failing loudly when something required is missing.

Resolution order for the assets root:
  1. `$MONARCH_ASSETS` (explicit override, e.g. a shared read-only asset mount)
  2. `<repo>/assets`            (vendored, the normal case)
  3. `/tmp/v16_assets`          (legacy session cache, kept so old commands still run)

Usage:
    from monarch_blender_v16.asset_paths import assets_root, require_asset
    ASSET_DIR = str(assets_root())
    hdr = require_asset("hdr/ferndale_studio_04_1k.hdr")
"""
from pathlib import Path
import os

_CANDIDATE_ROOTS = ("MONARCH_ASSETS",)
_LEGACY = Path("/tmp/v16_assets")


def repo_root() -> Path:
    """`.../Monarch.studio` regardless of cwd."""
    return Path(__file__).resolve().parents[2]


def asset_roots():
    roots = []
    env = os.environ.get("MONARCH_ASSETS")
    if env:
        roots.append(Path(env).expanduser())
    roots.append(repo_root() / "assets")
    roots.append(_LEGACY)
    return roots


def assets_root() -> Path:
    """First root that exists; falls back to the vendored path even if empty."""
    for root in asset_roots():
        if root.is_dir():
            return root
    return repo_root() / "assets"


def find_asset(rel: str):
    """Return the first existing path for `rel`, or None."""
    rel = rel.replace("\\", "/").lstrip("/")
    for root in asset_roots():
        cand = root / rel
        if cand.exists():
            return cand
    return None


def require_asset(rel: str) -> str:
    """Return an absolute asset path or raise with an actionable message."""
    found = find_asset(rel)
    if found is not None:
        return str(found)
    searched = "\n".join(f"  - {r / rel}" for r in asset_roots())
    raise FileNotFoundError(
        f"Monarch asset missing: {rel}\n"
        f"S earched:\n{searched}\n"
        f"Fix: the vendored assets live in {repo_root() / 'assets'} (Poly Haven, CC0).\n"
        f"     If a new asset is needed, add it there and commit it — do NOT point code at /tmp,\n"
        f"     because /tmp is wiped between sessions and the render will silently lose its lighting."
        .replace("S earched", "Searched")
    )


def report() -> dict:
    """Small diagnostic used by scripts/audit_repo.py."""
    out = {"repo_root": str(repo_root()), "resolved_root": str(assets_root()), "available": {}}
    for rel in ("hdr/ferndale_studio_04_1k.hdr",
                "hdr/spruit_sunrise_1k.hdr",
                "hdr/quarry_01_1k.hdr",
                "tex/brick_diffuse.jpg",
                "tex/brick_bump.jpg",
                "tex/brick_roughness.jpg",
                "tex/hardwood2_diffuse.jpg",
                "tex/hardwood2_bump.jpg",
                "tex/hardwood2_roughness.jpg",
                "tex/waternormals.jpg"):
        out["available"][rel] = find_asset(rel) is not None
    return out
