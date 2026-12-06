"""Sculpt the bombardier beetle body — real geometry, not spheres.

The whole reason the long film looked flat is visible in one comparison: the v17
planthopper pilot had eight sculpted meshes for one insect, the bombardier film
had `bpy.ops.mesh.primitive_uv_sphere_add`. This file builds the beetle the way
the pilot built the nymph — smooth SDF unions marched to a watertight mesh, so
the pronotum, the elytra suture, the shoulder and the abdominal tergites are all
one continuous surface instead of intersecting primitives.

Anatomy targeted (Brachinus / Stenaptinus):
  * broad head with mandibles and a raised ocular collar
  * wide pronotum shield, cordate, wider than the head
  * two domed elytra with a median suture and longitudinal striae, slightly
    truncate at the back so the pygidial tip is exposed (that is where the
    gland opening sits — the whole film is about that tip)
  * six legs and two antennae exported separately so they can be posed
  * surface setae on the legs and the elytral margin

Units: 1 unit = 1 mm, body ~11 units long, head at +Y, dorsal at +Z.

    .venv/bin/python3 projects/bombardier-beetle/build_beetle_assets.py
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
import trimesh
from skimage.measure import marching_cubes

OUT = Path(__file__).resolve().parent / "assets_meshes"
OUT.mkdir(parents=True, exist_ok=True)


def smin(a, b, k=0.12):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * h * k * (1.0 / 6.0)


def smax(a, b, k=0.08):
    return -smin(-a, -b, k)


def sd_ellipsoid(P, center, radii):
    c = np.asarray(center, dtype=np.float32).reshape(3, 1, 1, 1)
    r = np.asarray(radii, dtype=np.float32).reshape(3, 1, 1, 1)
    q = (P - c) / r
    k0 = np.sqrt((q * q).sum(axis=0) + 1e-12)
    k1 = np.sqrt(((q / r) ** 2).sum(axis=0) + 1e-12)
    return k0 * (k0 - 1.0) / k1


def sd_capsule(P, a, b, r_a, r_b=None):
    a = np.asarray(a, dtype=np.float32)[:, None, None, None]
    b = np.asarray(b, dtype=np.float32)[:, None, None, None]
    if r_b is None:
        r_b = r_a
    pa = P - a
    ba = b - a
    denom = (ba * ba).sum(axis=0) + 1e-12
    h = np.clip((pa * ba).sum(axis=0) / denom, 0.0, 1.0)
    d = pa - ba * h
    r = r_a + (r_b - r_a) * h
    return np.sqrt((d * d).sum(axis=0) + 1e-12) - r


def extract(sdf, xmin, xmax, nx, ymin, ymax, ny, zmin, zmax, nz, iters=8):
    verts, faces, _, _ = marching_cubes(sdf, level=0.0,
                                        spacing=((xmax - xmin) / (nx - 1),
                                                 (ymax - ymin) / (ny - 1),
                                                 (zmax - zmin) / (nz - 1)))
    verts[:, 0] += xmin
    verts[:, 1] += ymin
    verts[:, 2] += zmin
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=iters)
    mesh.fix_normals()
    return mesh


def build_body():
    t0 = time.time()
    # a beetle is a wedge: head + wide pronotum + tapering elytra
    nx, ny, nz = 150, 210, 110
    xmin, xmax = -6.0, 6.0
    ymin, ymax = -8.0, 7.0
    zmin, zmax = -3.4, 3.6
    xs = np.linspace(xmin, xmax, nx, dtype=np.float32)
    ys = np.linspace(ymin, ymax, ny, dtype=np.float32)
    zs = np.linspace(zmin, zmax, nz, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    P = np.stack([X, Y, Z])

    # ---------------------------------------------------------------- head
    head = sd_ellipsoid(P, (0.0, 5.0, 0.10), (1.55, 1.35, 1.05))
    frons = sd_capsule(P, (0.0, 5.5, 0.05), (0.0, 6.5, -0.25), 1.15, 0.72)
    sdf = smin(head, frons, k=0.35)
    # mandibles
    for sx in (-1, 1):
        mand = sd_capsule(P, (sx * 0.55, 6.2, -0.35), (sx * 0.72, 7.0, -0.75), 0.34, 0.10)
        sdf = smin(sdf, mand, k=0.10)
        # compound eye: a dome, blended tight so it reads as a separate organ
        eye = sd_ellipsoid(P, (sx * 1.28, 5.28, 0.56), (0.66, 0.74, 0.62))
        sdf = smin(sdf, eye, k=0.05)

    # ------------------------------------------------------------- pronotum
    # cordate, wider than the head, with a raised median keel
    # A pronotum is a shield that sits *on* the thorax, not a bulge that melts
    # into it. Tight blend + flared lateral corners + a real posterior edge.
    pro = sd_ellipsoid(P, (0.0, 3.10, 0.30), (2.62, 1.52, 1.06))
    sdf = smin(sdf, pro, k=0.14)
    for sx in (-1, 1):
        flare = sd_capsule(P, (sx * 1.9, 3.35, 0.22), (sx * 2.78, 2.85, -0.02), 0.52, 0.30)
        sdf = smin(sdf, flare, k=0.10)
    # transverse groove behind the pronotum: the seam between shield and elytra
    groove = 0.150 * np.exp(-((Y - 1.62) / 0.17) ** 2) * np.clip((Z + 0.2) / 0.6, 0.0, 1.0)
    sdf = sdf + groove
    keel = np.exp(-((X / 0.12) ** 2)) * np.exp(-(((Y - 3.05) / 1.5) ** 2))
    sdf = sdf - 0.045 * keel

    # --------------------------------------------------------------- elytra
    # two domes with a suture gap; the pair is wider than the pronotum and
    # truncates early so the pygidial tip stays exposed
    for sx in (-1, 1):
        ely = sd_ellipsoid(P, (sx * 1.02, -1.35, 0.62), (2.05, 4.35, 1.22))
        sdf = smin(sdf, ely, k=0.28)
    # median suture: a groove down the middle of the elytra
    suture = 0.105 * np.exp(-((X / 0.10) ** 2)) * np.clip((-Y + 2.4) / 1.2, 0.0, 1.0)
    sdf = sdf + suture
    # longitudinal striae: nine-ish ridges per elytron, the texture macro loves
    stria = 0.055 * np.cos(X * math.pi / 0.42) * np.clip((-Y + 2.6) / 1.5, 0.0, 1.0)
    stria *= np.clip((Y + 5.4) / 1.2, 0.0, 1.0)
    sdf = sdf - stria
    # lateral elytral margin lip
    for sx in (-1, 1):
        lip = sd_capsule(P, (sx * 3.02, 2.6, 0.15), (sx * 2.72, -4.2, 0.35), 0.30, 0.22)
        sdf = smin(sdf, lip, k=0.16)

    # ------------------------------------------------------------- abdomen
    # visible pygidial tip past the elytra: the gland opening is the subject
    abdomen = sd_ellipsoid(P, (0.0, -5.6, 0.10), (1.85, 1.9, 0.95))
    sdf = smin(sdf, abdomen, k=0.35)
    tip = sd_capsule(P, (0.0, -6.4, 0.05), (0.0, -7.35, -0.15), 0.62, 0.22)
    sdf = smin(sdf, tip, k=0.18)

    # ventral flattening: beetles are not eggs
    cut = -(Z + 0.95 - 0.14 * np.cos(X * 0.9))
    sdf = smax(sdf, cut, k=0.25)

    # sternite segmentation on the exposed tip
    seg = 0.022 * np.sin((Y + 5.2) * (2 * math.pi / 0.55)) * np.clip((-Y - 4.2) / 1.0, 0.0, 1.0)
    sdf = sdf - seg

    body = extract(sdf, xmin, xmax, nx, ymin, ymax, ny, zmin, zmax, nz, iters=10)
    body.export(OUT / "beetle_body.ply")
    print(f"[body] {len(body.vertices):,} verts, {len(body.faces):,} faces, "
          f"{time.time() - t0:.1f}s, watertight={body.is_watertight}")
    return body


def build_limb(name, points, radii, seg=28):
    """A tapered limb built from capsules along a polyline, as its own mesh so it
    can be posed per shot."""
    pts = np.asarray(points, dtype=np.float32)
    lo = pts.min(axis=0) - (max(radii) + 0.2)
    hi = pts.max(axis=0) + (max(radii) + 0.2)
    n = np.array([74, 74, 74])
    xs = np.linspace(lo[0], hi[0], n[0], dtype=np.float32)
    ys = np.linspace(lo[1], hi[1], n[1], dtype=np.float32)
    zs = np.linspace(lo[2], hi[2], n[2], dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    P = np.stack([X, Y, Z])
    sdf = None
    for i in range(len(pts) - 1):
        d = sd_capsule(P, pts[i], pts[i + 1], radii[i], radii[i + 1])
        sdf = d if sdf is None else smin(sdf, d, k=radii[i] * 0.55)
    mesh = extract(sdf, lo[0], hi[0], n[0], lo[1], hi[1], n[1], lo[2], hi[2], n[2], iters=6)
    mesh.export(OUT / f"{name}.ply")
    return mesh


def build_limbs():
    made = []
    # legs: coxa -> femur -> tibia -> tarsus, splayed like a ground beetle
    for side, sx in (("l", -1), ("r", 1)):
        for tag, (y0, reach, drop) in (("fore", (3.6, 1.55, -0.55)),
                                       ("mid", (0.6, 2.05, -0.85)),
                                       ("hind", (-2.8, 1.85, -0.75))):
            pts = [(sx * 1.35, y0, -0.45),
                   (sx * (1.35 + reach * 0.55), y0 + 0.25 * reach, drop * 0.75),
                   (sx * (1.35 + reach), y0 + 0.35 * reach, drop * 1.5),
                   (sx * (1.35 + reach * 1.18), y0 + 0.45 * reach, drop * 1.85)]
            radii = [0.30, 0.20, 0.13, 0.07]
            made.append(build_limb(f"leg_{tag}_{side}", pts, radii))
    # antennae: eleven-ish segments, long, filiform
    for side, sx in (("l", -1), ("r", 1)):
        pts = [(sx * 0.75, 5.7, 0.45),
               (sx * 1.35, 6.9, 0.85),
               (sx * 2.1, 7.9, 1.05),
               (sx * 2.9, 8.6, 1.15)]
        radii = [0.18, 0.14, 0.11, 0.08]
        made.append(build_limb(f"antenna_{side}", pts, radii))
    print(f"[limbs] {len(made)} meshes")


def main():
    build_body()
    build_limbs()
    total = sum(p.stat().st_size for p in OUT.glob("*.ply"))
    print(f"[done] {len(list(OUT.glob('*.ply')))} meshes, {total / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
